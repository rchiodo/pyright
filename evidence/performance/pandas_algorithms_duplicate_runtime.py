import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.core import algorithms
from pandas.tests.base import test_value_counts
from pandas.tests.series.methods import test_map

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(algorithms))
benchmark = ROOT / r"pandas\core\algorithms.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
for module, relative in [
    (test_value_counts, r"pandas\tests\base\test_value_counts.py"),
    (test_map, r"pandas\tests\series\methods\test_map.py"),
]:
    assert Path(inspect.getsourcefile(module)).read_text(encoding="utf-8") == (
        ROOT / relative
    ).read_text(encoding="utf-8")
tree = ast.parse(source)
methods = [algorithms.value_counts_internal, algorithms.map_array]
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-algorithms-duplicates" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-algorithms-duplicates", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["verdict"] == "verified additional duplicate message"
    ]
assert len(candidates) == 5
assert all(record["kind"] == "added" for record in candidates)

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
    op = "STORE_ATTR" if isinstance(node.ctx, ast.Store) else "LOAD_ATTR"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(node.value))),
        str(source_path),
        "eval",
    )
    expressions[(node.lineno, node.col_offset, node.end_col_offset, op, name)] = (record, compiled)

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    method.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(method)}
    for method in methods
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"LOAD_ATTR", "STORE_ATTR"}:
        return
    position = instruction.positions
    key = (
        position.lineno,
        position.col_offset,
        position.end_col_offset,
        instruction.opname,
        instruction.argval,
    )
    if key not in expressions:
        return
    frame = sys._getframe(1)
    record, compiled = expressions[key]
    receiver = eval(compiled, frame.f_globals, frame.f_locals)
    assert isinstance(receiver, pd.Series) and hasattr(receiver, instruction.argval)
    events.append({"record_identity": identity(record), "receiver": type(receiver).__name__})


monitoring.use_tool_id(tool_id, "pandas algorithms duplicate exact accesses")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    test_value_counts.test_value_counts_bins(pd.Series, False)
    test_map.test_map_dict_ignore_na(dict)
    test_map.test_map_dict_ignore_na(pd.Series)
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

output = FILES / "pandas-algorithms-duplicate-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 3,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original access or assignment "
                "executed, then the receiver was separately evaluated. These tests cover selected "
                "inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} algorithms duplicate differences; saved {output}")
