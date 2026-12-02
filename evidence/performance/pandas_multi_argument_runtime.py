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
from pandas.core.indexes import multi
from pandas.tests.indexes.multi import test_partial_indexing

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(multi))
benchmark = ROOT / r"pandas\core\indexes\multi.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
test_source = Path(inspect.getsourcefile(test_partial_indexing))
assert test_source.read_text(encoding="utf-8") == (
    ROOT / r"pandas\tests\indexes\multi\test_partial_indexing.py"
).read_text(encoding="utf-8")
tree = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-multi-arguments" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-multi-arguments", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["kind"] == "changed"
        and record["new_rule"] == "reportArgumentType"
        and record["start"]["line"] in {
            2320, 2463, 2693, 3095, 3332, 3386, 3387, 3391, 3409, 3411, 3413, 3414
        }
    ]
assert len(candidates) == 12
assert all(not record["pairing_ambiguous"] for record in candidates)

expressions = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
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
    node, argument = nodes[0]
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(argument))),
        str(source_path),
        "eval",
    )
    expressions.setdefault((node.lineno, node.col_offset, node.end_col_offset), []).append(
        (record, compiled)
    )

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}


def register(code, offset):
    if code.co_filename != str(source_path) or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname != "CALL":
        return
    position = instruction.positions
    key = (position.lineno, position.col_offset, position.end_col_offset)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled in expressions[key]:
        value = eval(compiled, frame.f_globals, frame.f_locals)
        if isinstance(value, (tuple, list)):
            assert value and all(isinstance(item, np.ndarray) for item in value)
            actual = f"{type(value).__name__}[ndarray]"
        else:
            assert isinstance(value, (np.ndarray, pd.Index))
            actual = type(value).__name__
        events.append({"record_identity": identity(record), "argument": actual})


monitoring.use_tool_id(tool_id, "pandas MultiIndex argument exact calls")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    frame = test_partial_indexing.df.__wrapped__()
    test_partial_indexing.test_get_loc_partial_timestamp_multiindex(frame)
    test_partial_indexing.test_partial_string_timestamp_multiindex(frame)

    idx = pd.MultiIndex.from_product([range(3), ["x", "y"]])
    assert idx.get_loc(1) == slice(2, 4)
    np.testing.assert_array_equal(idx.get_locs((slice(0, 2), slice(None))), np.arange(6))
    np.testing.assert_array_equal(idx.get_locs((slice(0, 2, 2), slice(None))), [0, 1, 4, 5])
    assert list(idx.drop("x", level=1)) == [(0, "y"), (1, "y"), (2, "y")]
    assert idx.sortlevel()[0].equals(idx)
    appended = idx.append(pd.Index([(3, "z")], tupleize_cols=False))
    assert list(appended) == list(idx) + [(3, "z")]

    unsorted = pd.MultiIndex.from_tuples([("b", 1), ("a", 0), ("b", 1), ("a", 1)])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
        location = unsorted.get_loc(("b", 1))
    assert list(unsorted[location]) == [("b", 1), ("b", 1)]
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    assert witnesses, record
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-multi-argument-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 2,
            "public_operation_probes": 7,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original call executed, then "
                "the argument was separately evaluated. Two original tests and seven public "
                "operation probes cover only the selected inputs; source-text equality "
                "normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} MultiIndex argument differences; saved {output}")
