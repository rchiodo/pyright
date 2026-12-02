import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests.indexes.interval import test_indexing

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(test_indexing))
benchmark = ROOT / r"pandas\tests\indexes\interval\test_indexing.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
tree = ast.parse(source)
methods = [
    test_indexing.TestGetItem.test_getitem,
    test_indexing.TestGetLoc.test_get_loc_datetimelike_nonoverlapping,
    test_indexing.TestGetLoc.test_get_loc_datetimelike_overlapping,
    test_indexing.TestGetIndexer.test_get_indexer_categorical_with_nans,
]
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-interval-indexing" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-interval-indexing", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["start"]["line"] in {38, 42, 48, 175, 180, 204, 209, 355}
    ]
assert len(candidates) == 14
baseline = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-baseline-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]

expressions = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    if record["new_rule"] == "reportAttributeAccessIssue":
        name = record["new_message"].split('attribute "', 1)[1].split('"', 1)[0]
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
        expression = node.value
        key = (node.lineno, node.col_offset, node.end_col_offset, "LOAD_ATTR", name)
        check = "attribute"
    else:
        assert record["new_rule"] == "reportArgumentType"
        nodes = [
            (node, arg)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for arg in node.args
            if arg.lineno == line
            and arg.col_offset == start
            and arg.end_lineno == line
            and arg.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node, expression = nodes[0]
        key = (node.lineno, node.col_offset, node.end_col_offset, "CALL", None)
        check = "index" if line in {38, 42, 48} else "endpoint"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
        str(source_path),
        "eval",
    )
    expressions.setdefault(key, []).append((record, compiled, check))

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    method.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(method)}
    for method in methods
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    position = instruction.positions
    if instruction.opname not in {"CALL", "LOAD_ATTR"}:
        return
    key = (
        position.lineno,
        position.col_offset,
        position.end_col_offset,
        instruction.opname,
        instruction.argval if instruction.opname == "LOAD_ATTR" else None,
    )
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled, check in expressions[key]:
        value = eval(compiled, frame.f_globals, frame.f_locals)
        if check == "attribute":
            assert isinstance(value, (pd.Interval, pd.IntervalIndex)) and hasattr(value, instruction.argval)
        elif check == "index":
            assert isinstance(value, pd.IntervalIndex)
        else:
            assert isinstance(value, (pd.Timestamp, pd.Timedelta))
        events.append({"record_identity": identity(record), "receiver_or_argument": type(value).__name__})


monitoring.use_tool_id(tool_id, "pandas interval indexing exact operations")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    item_tests = test_indexing.TestGetItem()
    for closed in ("right", "left"):
        item_tests.test_getitem(closed)
    loc_tests = test_indexing.TestGetLoc()
    breaks = [
        pd.date_range("2018-01-01", periods=4),
        pd.date_range("2018-01-01", periods=4, tz="US/Eastern"),
        pd.timedelta_range("0 days", periods=4),
    ]
    for values in breaks:
        loc_tests.test_get_loc_datetimelike_nonoverlapping(values)
    arrays = [
        (pd.date_range("2018-01-01", periods=4), pd.date_range("2018-01-03", periods=4)),
        (
            pd.date_range("2018-01-01", periods=4, tz="US/Eastern"),
            pd.date_range("2018-01-03", periods=4, tz="US/Eastern"),
        ),
        (pd.timedelta_range("0 days", periods=4), pd.timedelta_range("2 days", periods=4)),
    ]
    for values in arrays:
        loc_tests.test_get_loc_datetimelike_overlapping(values)
    test_indexing.TestGetIndexer().test_get_indexer_categorical_with_nans()
finally:
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    assert witnesses, record
    same_span = [
        diagnostic["message"]
        for diagnostic in baseline
        if diagnostic["file"].casefold() == record["file"]
        and diagnostic["range"]["start"]["line"] + 1 == record["start"]["line"]
        and diagnostic["range"]["start"]["character"] + 1 == record["start"]["character"]
        and diagnostic["range"]["end"]["line"] + 1 == record["end"]["line"]
        and diagnostic["range"]["end"]["character"] + 1 == record["end"]["character"]
        and diagnostic["severity"] == record["severity"]
    ]
    matches.append({"record": record, "events": witnesses, "baseline_same_span": same_span})

output = FILES / "pandas-interval-indexing-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 9,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original operation executed; "
                "the receiver or argument was separately evaluated. These tests cover only "
                "selected inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} interval-indexing differences; saved {output}")
