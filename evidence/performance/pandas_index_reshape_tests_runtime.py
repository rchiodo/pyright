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
from pandas.tests.indexes.categorical import test_category
from pandas.tests.indexes.datetimes import test_partial_slicing, test_setops
from pandas.tests.reshape import test_pivot
from pandas.tests.reshape.concat import test_concat

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_category, r"pandas\tests\indexes\categorical\test_category.py"),
    (test_partial_slicing, r"pandas\tests\indexes\datetimes\test_partial_slicing.py"),
    (test_setops, r"pandas\tests\indexes\datetimes\test_setops.py"),
    (test_concat, r"pandas\tests\reshape\concat\test_concat.py"),
    (test_pivot, r"pandas\tests\reshape\test_pivot.py"),
)
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-index-reshape-tests" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-index-reshape-tests", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 23

expressions = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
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
        operation, check, operands = "LOAD_ATTR", "attribute", (node.value,)
    elif record["file"].endswith(r"\tests\indexes\datetimes\test_partial_slicing.py") and line == 373:
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Subscript)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        operation, name, check, operands = "BINARY_SUBSCR", None, "indexing", (node.value, node.slice)
    else:
        assert rule == "reportArgumentType", record
        nodes = [
            (node, expression)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for argument in node.args
            for expression in ast.walk(argument)
            if isinstance(expression, ast.expr)
            and expression.lineno == line
            and expression.col_offset == start
            and expression.end_lineno == line
            and expression.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node, argument = nodes[0]
        operation, name, check, operands = "CALL", None, "argument", (argument,)
    compiled = [
        compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(operand))), source_path, "eval")
        for operand in operands
    ]
    key = (source_path, node.lineno, node.col_offset, node.end_col_offset, operation, name)
    expressions.setdefault(key, []).append((record, check, compiled))

events = []
seen = set()
context = ""
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}
source_paths = {path for path, _ in sources.values()}


def register(code, offset):
    if code.co_filename not in source_paths or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR", "BINARY_SUBSCR"}:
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
        values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled]
        if check == "attribute":
            value = values[0]
            assert isinstance(value, (pd.Index, pd.Timestamp, pd.Categorical))
            assert hasattr(value, instruction.argval)
        elif check == "indexing":
            assert isinstance(values[0], pd.Series) and isinstance(values[1], pd.Timestamp)
        else:
            value = values[0]
            if isinstance(value, dict):
                assert None in value.values() and all(
                    item is None or isinstance(item, pd.DataFrame) for item in value.values()
                )
            elif value is None:
                assert record["file"].endswith(r"\tests\reshape\concat\test_concat.py")
            elif isinstance(value, list):
                assert all(item is None or isinstance(item, (pd.Series, pd.DataFrame)) for item in value)
            else:
                assert isinstance(value, (pd.Index, pd.Series))
        types = [type(value).__name__ for value in values]
        witness_key = (identity(record), tuple(types), context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {"record_identity": identity(record), "observed_types": types, "scenario": context}
            )


monitoring.use_tool_id(tool_id, "pandas index and reshape test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "original categorical drop_duplicates test with abb"
        expected = {
            "first": np.array([False, False, True]),
            "last": np.array([False, True, False]),
            False: np.array([False, True, True]),
        }
        test_category.TestCategoricalIndex().test_drop_duplicates(list("abb"), list("abc"), expected)
        context = "original categorical view_i8 test; indivisible-size views intentionally raise ValueError"
        test_category.TestCategoricalIndex2().test_view_i8()
        context = "original partial_slicing_dataframe test; invalid DataFrame keys intentionally raise KeyError"
        test_partial_slicing.TestSlicing().test_partial_slicing_dataframe()
        context = "original partial_slicing_with_multiindex_series test"
        test_partial_slicing.TestSlicing().test_partial_slicing_with_multiindex_series()
        context = "original union_freq_infer test"
        test_setops.TestDatetimeIndexSetOps().test_union_freq_infer()
        context = "original dti_intersection test"
        test_setops.TestDatetimeIndexSetOps().test_dti_intersection()
        context = "original concat_keys_with_none test"
        test_concat.TestConcatenate().test_concat_keys_with_none()
        context = "original concat_bug_1719 test"
        test_concat.TestConcatenate().test_concat_bug_1719()
        context = "original pivot_columns_lexsorted test"
        test_pivot.TestPivotTable().test_pivot_columns_lexsorted()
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


matches = []
unobserved = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    if not witnesses:
        unobserved.append(record)
        continue
    matches.append(
        {
            "record": record,
            "events": witnesses,
            "baseline_same_span": messages_at_span(baseline, record),
            "candidate_same_span": messages_at_span(candidate, record),
        }
    )

output = FILES / "pandas-index-reshape-tests-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 9,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed; receivers, "
                "arguments and indexing keys were evaluated separately. The categorical "
                "view test intentionally expects ValueError before the successful divisible "
                "view, and the partial DataFrame slicing test expects KeyError for invalid "
                "column labels. Tests cover selected inputs. pandas concat accepts and drops "
                "None at runtime although its objs annotation excludes None. "
                "Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} index/reshape differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-index-reshape-tests-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
assert len(new_matches) == 6
replay_input.write_text(
    json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
