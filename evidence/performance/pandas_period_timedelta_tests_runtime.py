import ast
import copy
import dis
import importlib
import inspect
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tests.indexes.datetimes.methods import test_astype
from pandas.tests.indexes.period import test_indexing as period_indexing
from pandas.tests.indexes.period.methods import test_to_timestamp
from pandas.tests.indexes.timedeltas import test_indexing as timedelta_indexing

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_astype, r"pandas\tests\indexes\datetimes\methods\test_astype.py"),
    (test_to_timestamp, r"pandas\tests\indexes\period\methods\test_to_timestamp.py"),
    (period_indexing, r"pandas\tests\indexes\period\test_indexing.py"),
    (timedelta_indexing, r"pandas\tests\indexes\timedeltas\test_indexing.py"),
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
if "pandas-period-timedelta-tests" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-period-timedelta-tests", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 21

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
        operation, check, expression = "LOAD_ATTR", "attribute", node.value
    else:
        assert rule == "reportArgumentType", record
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
        operation, name, check = "CALL", None, "argument"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
        source_path,
        "eval",
    )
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
        if check == "attribute":
            assert isinstance(value, (pd.Index, pd.Timestamp, pd.Timedelta))
            assert hasattr(value, instruction.argval)
        else:
            assert isinstance(value, pd.Index) or (
                isinstance(value, list)
                and len(value) == 2
                and all(isinstance(item, pd.Series) for item in value)
            )
        witness_key = (identity(record), type(value).__name__, context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "observed_type": type(value).__name__,
                    "scenario": context,
                }
            )


monitoring.use_tool_id(tool_id, "pandas period and timedelta test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        context = "reload original period test module to execute its fixture inputs"
        importlib.reload(period_indexing)
        context = "original test_to_timestamp_non_contiguous"
        test_to_timestamp.TestToTimestamp().test_to_timestamp_non_contiguous()
        context = "original period test_getitem_index"
        period_indexing.TestGetItem().test_getitem_index()
        context = "original period test_getitem_partial"
        period_indexing.TestGetItem().test_getitem_partial()
        context = "original period test_get_indexer_mismatched_dtype_different_length"
        period_indexing.TestGetIndexer().test_get_indexer_mismatched_dtype_different_length(
            period_indexing.rng
        )
        context = "original timedelta test_get_loc_key_unit_mismatch"
        timedelta_indexing.TestGetLoc().test_get_loc_key_unit_mismatch()
        context = "original timedelta test_get_loc_key_unit_mismatch_not_castable; KeyError is expected"
        timedelta_indexing.TestGetLoc().test_get_loc_key_unit_mismatch_not_castable()
        context = "original timedelta test_get_loc"
        timedelta_indexing.TestGetLoc().test_get_loc()
        context = "original test_dti_astype_asobject_around_dst_transition with US/Eastern"
        test_astype.TestDatetimeIndex().test_dti_astype_asobject_around_dst_transition("US/Eastern")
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

output = FILES / "pandas-period-timedelta-tests-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 8,
            "module_reload": "period test module reloaded to execute its fixture-input expressions",
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed; receivers "
                "and arguments were evaluated separately. The period module was reloaded to "
                "exercise its original module-level fixture inputs. The non-castable timedelta "
                "test intentionally expects KeyError. Tests cover selected inputs. "
                "Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} period/timedelta differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-period-timedelta-tests-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
assert len(new_matches) == 10
replay_input.write_text(
    json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
