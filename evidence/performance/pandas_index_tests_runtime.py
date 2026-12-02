import ast
import copy
import dis
import inspect
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tests.indexes import test_setops
from pandas.tests.indexes.interval import test_setops as interval_setops
from pandas.tests.indexes.multi import test_constructors
from pandas.tests.indexes.period import test_setops as period_setops
from pandas.tests.indexes.ranges import test_range

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
GROUPS = {
    "pandas-multi-constructors": (
        test_constructors,
        ROOT / r"pandas\tests\indexes\multi\test_constructors.py",
        10,
    ),
    "pandas-index-setops": (
        test_setops,
        ROOT / r"pandas\tests\indexes\test_setops.py",
        11,
    ),
    "pandas-range-tests": (
        test_range,
        ROOT / r"pandas\tests\indexes\ranges\test_range.py",
        11,
    ),
    "pandas-period-setops": (
        period_setops,
        ROOT / r"pandas\tests\indexes\period\test_setops.py",
        10,
    ),
    "pandas-interval-setops": (
        interval_setops,
        ROOT / r"pandas\tests\indexes\interval\test_setops.py",
        9,
    ),
}
INVOCATIONS = {
    "pandas-multi-constructors": 6,
    "pandas-index-setops": 5,
    "pandas-range-tests": 5,
    "pandas-period-setops": 4,
    "pandas-interval-setops": 5,
}
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
sources = {}
candidates = {}
for group, (module, benchmark, count) in GROUPS.items():
    source_path = Path(inspect.getsourcefile(module))
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[group] = (source_path, ast.parse(source))
    if group in manifest:
        candidates[group] = select_records(group, records)
    else:
        candidates[group] = [
            record
            for record in records
            if record["file"] == str(benchmark).casefold() and record["verdict"] == "unreviewed"
        ]
    assert len(candidates[group]) == count, group

expressions = {}
for group, group_records in candidates.items():
    source_path, tree = sources[group]
    for record in group_records:
        line = record["start"]["line"]
        start = record["start"]["character"] - 1
        end = record["end"]["character"] - 1
        rule = record["new_rule"] or record["old_rule"]
        if rule == "reportAttributeAccessIssue":
            name = (record["new_message"] or record["old_message"]).split('attribute "', 1)[1].split('"', 1)[0]
            nodes = [
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Attribute)
                and node.attr == name
                and node.end_lineno == line
                and node.end_col_offset == end
                and node.end_col_offset - len(node.attr) == start
            ]
            assert len(nodes) == 1, record
            node = nodes[0]
            expression, op, check = node.value, "LOAD_ATTR", "attribute"
        else:
            assert rule == "reportArgumentType"
            nodes = [
                (node, argument)
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                for argument in node.args
                if argument.lineno == line
                and argument.col_offset == start
                and argument.end_lineno == line
                and argument.end_col_offset == end
            ]
            assert len(nodes) == 1, record
            node, expression = nodes[0]
            op, name, check = "CALL", None, "argument"
        compiled = compile(
            ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
            str(source_path),
            "eval",
        )
        key = (str(source_path), node.lineno, node.col_offset, node.end_col_offset, op, name)
        expressions.setdefault(key, []).append((record, check, compiled))

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}
source_paths = {str(source_path) for source_path, _ in sources.values()}


def register(code, offset):
    if code.co_filename not in source_paths or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR"}:
        return
    position = instruction.positions
    key = (
        code.co_filename,
        position.lineno,
        position.col_offset,
        position.end_col_offset,
        instruction.opname,
        instruction.argval if instruction.opname == "LOAD_ATTR" else None,
    )
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, check, compiled in expressions[key]:
        value = eval(compiled, frame.f_globals, frame.f_locals)
        assert isinstance(value, pd.Index)
        if check == "attribute":
            assert hasattr(value, instruction.argval)
        events.append({"record_identity": identity(record), "receiver_or_argument": type(value).__name__})


monitoring.use_tool_id(tool_id, "pandas index test exact operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        for name in (
            "test_constructor_single_level",
            "test_from_arrays_empty",
            "test_from_product_empty_one_level",
            "test_from_product_rangeindex",
            "test_datetimeindex",
            "test_constructor_with_tz",
        ):
            getattr(test_constructors, name)()
        tests = test_setops.TestSetOps()
        tests.test_intersection_base(pd.Index([0, 1, 2, 3]))
        tests.test_symmetric_difference(pd.Index([0, 1, 2, 3]))
        tests.test_symmetric_difference(pd.MultiIndex.from_tuples([("a", 1), ("b", 2), ("c", 3)]))
        unsorted = test_setops.TestSetOpsUnsorted()
        unsorted.test_difference_incomparable("difference")
        unsorted.test_difference_incomparable("symmetric_difference")
        range_tests = test_range.TestRangeIndex()
        for name in (
            "test_insert",
            "test_delete",
            "test_delete_preserves_rangeindex_list_at_end",
            "test_delete_all_preserves_rangeindex",
            "test_slice_keep_name",
        ):
            getattr(range_tests, name)()
        period_tests = period_setops.TestPeriodIndex()
        for name in ("test_union_misc", "test_intersection", "test_intersection_cases"):
            getattr(period_tests, name)(None)
        period_tests.test_intersection(False)
        interval_tests = interval_setops.TestIntervalIndex()
        for name in (
            "test_union",
            "test_intersection",
            "test_intersection_empty_result",
            "test_difference",
            "test_symmetric_difference",
        ):
            getattr(interval_tests, name)("right", None)
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

baseline = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-baseline-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]
candidate = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-candidate-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]


def messages_at_span(diagnostics, record):
    return [
        diagnostic["message"]
        for diagnostic in diagnostics
        if diagnostic["file"].casefold() == record["file"]
        and diagnostic["range"]["start"]["line"] + 1 == record["start"]["line"]
        and diagnostic["range"]["start"]["character"] + 1 == record["start"]["character"]
        and diagnostic["range"]["end"]["line"] + 1 == record["end"]["line"]
        and diagnostic["range"]["end"]["character"] + 1 == record["end"]["character"]
        and diagnostic["severity"] == record["severity"]
    ]


group_matches = {}
for group, group_records in candidates.items():
    matches = []
    removed_matches = []
    for record in group_records:
        witnesses = [event for event in events if event["record_identity"] == identity(record)]
        assert witnesses, record
        match = {
            "record": record,
            "events": witnesses,
            "baseline_same_span": messages_at_span(baseline, record),
            "candidate_same_span": messages_at_span(candidate, record),
        }
        (removed_matches if record["kind"] == "removed" else matches).append(match)
    group_matches[group] = (matches, removed_matches)
    output = FILES / f"{group}-runtime.json"
    output.write_text(
        json.dumps(
            {
                "pandas": pd.__version__,
                "numpy": np.__version__,
                "source_text_matches_checkout_after_newline_normalization": True,
                "original_test_invocations": INVOCATIONS[group],
                "matches": matches,
                "removed_matches": removed_matches,
                "limitation": (
                    "Instruction monitoring confirms each recorded original operation executed; "
                    "the receiver or argument was separately evaluated. These tests cover "
                    "selected inputs, and source-text equality normalizes line endings."
                )
                + (
                    " The MultiIndex invalid-argument case deliberately raises the TypeError "
                    "expected by the original test; its Index receiver has the method."
                    if group == "pandas-index-setops"
                    else ""
                ),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Witnessed {len(matches)} present and {len(removed_matches)} removed differences in {group}; saved {output}")

period_matches, period_removals = group_matches["pandas-period-setops"]
interval_matches, _ = group_matches["pandas-interval-setops"]
combined = FILES / "pandas-period-interval-setops-runtime.json"
combined.write_text(
    json.dumps(
        {"matches": period_matches + interval_matches, "removed_matches": period_removals},
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Saved combined period and interval replay input: {combined}")
