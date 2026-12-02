import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests.arithmetic import test_datetime64

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(test_datetime64))
benchmark = ROOT / r"pandas\tests\arithmetic\test_datetime64.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
tree = ast.parse(source)
methods = [
    test_datetime64.TestDatetime64Arithmetic.test_dt64arr_add_dtlike_raises,
    test_datetime64.TestDatetime64OverflowHandling.test_datetimeindex_sub_datetimeindex_overflow,
]
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-arithmetic-datetime" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-arithmetic-datetime", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["start"]["line"] in {1067, 1068, 1070, 1718, 1722}
        and record["new_rule"] == "reportAttributeAccessIssue"
    ]
assert len(candidates) == 10
assert sum(record["kind"] == "added" for record in candidates) == 5
assert sum(record["kind"] == "changed" for record in candidates) == 5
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
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(node.value))),
        str(source_path),
        "eval",
    )
    expressions.setdefault((node.lineno, node.col_offset, node.end_col_offset, name), []).append(
        (record, compiled)
    )

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    method.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(method)}
    for method in methods
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname != "LOAD_ATTR":
        return
    position = instruction.positions
    key = (position.lineno, position.col_offset, position.end_col_offset, instruction.argval)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled in expressions[key]:
        receiver = eval(compiled, frame.f_globals, frame.f_locals)
        assert isinstance(receiver, pd.Timestamp) and hasattr(receiver, instruction.argval)
        events.append({"record_identity": identity(record), "receiver": type(receiver).__name__})


monitoring.use_tool_id(tool_id, "pandas datetime arithmetic exact accesses")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    arithmetic = test_datetime64.TestDatetime64Arithmetic()
    arithmetic.test_dt64arr_add_dtlike_raises(None, pd.Series)
    arithmetic.test_dt64arr_add_dtlike_raises("UTC", pd.Series)
    test_datetime64.TestDatetime64OverflowHandling().test_datetimeindex_sub_datetimeindex_overflow()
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
    assert same_span
    matches.append({"record": record, "events": witnesses, "baseline_same_span": same_span})

output = FILES / "pandas-arithmetic-datetime-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 3,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original access executed, "
                "then the receiver was separately evaluated. These tests cover selected "
                "inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} datetime arithmetic differences; saved {output}")
