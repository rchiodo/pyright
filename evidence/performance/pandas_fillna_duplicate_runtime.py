import ast
import copy
import dis
import inspect
import json
import sys
import warnings
from pathlib import Path

import pandas as pd
from pandas.tests.series.methods import test_fillna

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(test_fillna))
benchmark = ROOT / r"pandas\tests\series\methods\test_fillna.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
tree = ast.parse(source)
methods = [
    test_fillna.TestFillnaPad.test_series_fillna_limit,
    test_fillna.TestFillnaPad.test_series_pad_backfill_limit,
]
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-fillna-duplicates" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-fillna-duplicates", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["verdict"] == "verified additional duplicate message"
        and 990 <= record["start"]["line"] <= 1030
    ]
assert len(candidates) == 8
assert all(record["kind"] == "added" for record in candidates)

expressions = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    nodes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr == "reindex"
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
    expressions[(node.lineno, node.col_offset, node.end_col_offset)] = (record, compiled)

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    method.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(method)}
    for method in methods
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname != "LOAD_ATTR" or instruction.argval != "reindex":
        return
    position = instruction.positions
    key = (position.lineno, position.col_offset, position.end_col_offset)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    record, compiled = expressions[key]
    receiver = eval(compiled, frame.f_globals, frame.f_locals)
    assert isinstance(receiver, pd.Series) and hasattr(receiver, "reindex")
    events.append({"record_identity": identity(record), "receiver": type(receiver).__name__})


monitoring.use_tool_id(tool_id, "pandas fillna duplicate exact accesses")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    tests = test_fillna.TestFillnaPad()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        tests.test_series_fillna_limit()
        tests.test_series_pad_backfill_limit()
finally:
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    assert witnesses, record
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-fillna-duplicate-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 2,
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
print(f"Witnessed {len(matches)} fillna duplicate differences; saved {output}")
