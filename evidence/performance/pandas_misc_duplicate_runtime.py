import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests import test_multilevel
from pandas.tests.reshape.concat import test_categorical
from pandas.tests.reshape.merge import test_join

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
scenarios = [
    (test_join, r"pandas\tests\reshape\merge\test_join.py", test_join.TestJoin.test_join_many, {660, 663, 664, 666, 671}),
    (
        test_categorical,
        r"pandas\tests\reshape\concat\test_categorical.py",
        test_categorical.TestCategoricalConcat.test_categorical_concat_gh7864,
        {214, 215, 218, 221},
    ),
    (test_multilevel, r"pandas\tests\test_multilevel.py", test_multilevel.TestMultiLevel.test_level_with_tuples, {190, 215}),
]
sources = {}
for module, relative, method, lines in scenarios:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (source_path, ast.parse(source), method, lines)

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-misc-duplicates" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-misc-duplicates", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] in sources
        and record["start"]["line"] in sources[record["file"]][3]
        and record["verdict"] == "verified additional duplicate message"
    ]
assert len(candidates) == 13
assert all(record["kind"] == "added" for record in candidates)

expressions = {}
for record in candidates:
    source_path, tree, method, _ = sources[record["file"]]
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
    expressions[(method.__code__, node.lineno, node.col_offset, node.end_col_offset, op, name)] = (
        record,
        compiled,
    )

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    method.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(method)}
    for _, _, method, _ in scenarios
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"LOAD_ATTR", "STORE_ATTR"}:
        return
    position = instruction.positions
    key = (
        code,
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
    assert isinstance(receiver, (pd.Series, pd.DataFrame)) and hasattr(receiver, instruction.argval)
    events.append({"record_identity": identity(record), "receiver": type(receiver).__name__})


monitoring.use_tool_id(tool_id, "pandas join categorical and multiindex exact accesses")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    test_join.TestJoin().test_join_many()
    test_categorical.TestCategoricalConcat().test_categorical_concat_gh7864()
    test_multilevel.TestMultiLevel().test_level_with_tuples()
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

output = FILES / "pandas-misc-duplicate-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 3,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original access or assignment "
                "executed, then the receiver was separately evaluated. The final join is "
                "deliberately called with invalid arguments and raises the test's expected "
                "ValueError; the DataFrame receiver still has join. These tests cover selected "
                "inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} join, categorical, and MultiIndex duplicate differences; saved {output}")
