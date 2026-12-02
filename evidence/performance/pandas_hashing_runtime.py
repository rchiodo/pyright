import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tests.util import test_hashing

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(test_hashing))
benchmark = ROOT / r"pandas\tests\util\test_hashing.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
tree = ast.parse(source)
names = [
    "test_hash_tuples",
    "test_multiindex_unique",
    "test_categorical_with_nan_consistency",
    "test_df_encoding",
    "test_same_len_hash_collisions",
]
functions = {name: getattr(test_hashing, name) for name in names}
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-hashing" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-hashing", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["kind"] == "changed"
        and record["start"]["line"] in {89, 110, 271, 272, 315, 316, 317, 350}
    ]
assert len(candidates) == 14
assert all(not record["pairing_ambiguous"] for record in candidates)

expressions = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"]
    if rule == "reportAttributeAccessIssue":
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
        op = "LOAD_ATTR"
    elif rule == "reportIndexIssue":
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Subscript)
            and node.value.lineno == line
            and node.value.col_offset == start
            and node.value.end_col_offset == end
        ]
        op = "BINARY_SUBSCR"
    else:
        assert rule == "reportOperatorIssue" and "Operator \"in\"" in record["new_message"]
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        op = "CONTAINS_OP"
    assert len(nodes) == 1, record
    node = nodes[0]
    receiver = node.comparators[0] if isinstance(node, ast.Compare) else node.value
    compiled_receiver = compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(receiver))), str(source_path), "eval")
    compiled_operation = compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(node))), str(source_path), "eval")
    key = (node.lineno, node.col_offset, node.end_col_offset, op)
    expressions.setdefault(key, []).append((record, compiled_receiver, compiled_operation))

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {
    function.__code__: {instruction.offset: instruction for instruction in dis.get_instructions(function)}
    for function in functions.values()
}


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    position = instruction.positions
    key = (position.lineno, position.col_offset, position.end_col_offset, instruction.opname)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled_receiver, compiled_operation in expressions[key]:
        receiver = eval(compiled_receiver, frame.f_globals, frame.f_locals)
        assert isinstance(receiver, (pd.Series, np.ndarray))
        result = eval(compiled_operation, frame.f_globals, frame.f_locals)
        if record["new_rule"] == "reportOperatorIssue":
            assert isinstance(result, (bool, np.bool_)) and result
        events.append(
            {
                "line": record["start"]["line"],
                "character": record["start"]["character"],
                "rule": record["new_rule"],
                "receiver": type(receiver).__name__,
                "result": type(result).__name__,
                "record_identity": identity(record),
            }
        )


monitoring.use_tool_id(tool_id, "pandas hashing exact operations")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
for code in instruction_maps:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    functions["test_hash_tuples"]()
    functions["test_multiindex_unique"]()
    functions["test_categorical_with_nan_consistency"]()
    functions["test_df_encoding"]()
    functions["test_same_len_hash_collisions"](0, 0)
finally:
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = [
    {"record": record, "events": [event for event in events if event["record_identity"] == identity(record)]}
    for record in candidates
]
assert all(item["events"] for item in matches), [
    item["record"] for item in matches if not item["events"]
]
output = FILES / "pandas-hashing-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "test_invocations": 5,
            "matches": matches,
            "limitation": (
                "Python instruction monitoring confirms each recorded original operation executed; "
                "the receiver and operation were separately evaluated. These tests cover only the "
                "selected inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} hashing differences; saved {output}")
