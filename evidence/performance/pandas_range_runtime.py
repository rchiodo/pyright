import ast
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
import pandas._testing as tm
from pandas.tests.indexes.ranges import test_setops

from runtime_record_targets import select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
relative = r"pandas\tests\indexes\ranges\test_setops.py"
source_path = Path(inspect.getsourcefile(test_setops))
source = source_path.read_text(encoding="utf-8")
assert source == (ROOT / relative).read_text(encoding="utf-8")
benchmark = str(ROOT / relative).casefold()
test_names = {
    "test_intersection_mismatched_dtype",
    "test_intersection_empty",
    "test_difference",
    "test_difference_mismatched_step",
    "test_symmetric_difference",
}
tree = ast.parse(source)
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TestRangeIndexSetOps")
tests = [
    node for node in owner.body
    if isinstance(node, ast.FunctionDef) and node.name in test_names
]
assert len(tests) == len(test_names)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("pandas-range", audit["projects"]["pandas"]["records"])
assert len(records) == 27 and all(
    item["file"] == benchmark
    and item["new_message"]
    and "ndarray[Any, Unknown]" in item["new_message"]
    and any(test.lineno <= item["start"]["line"] <= test.end_lineno for test in tests)
    for item in records
)

argument_positions = {}
for record in records:
    if record["new_rule"] != "reportArgumentType":
        continue
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    positions = [
        index
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "assert_index_equal"
        for index, argument in enumerate(node.args[:2])
        if argument.lineno == line
        and argument.end_lineno == line
        and argument.col_offset == start
        and argument.end_col_offset == end
    ]
    assert len(positions) == 1, record
    argument_positions[(line, start, end)] = positions[0]

original_getattribute = pd.Index.__getattribute__
had_own_getattribute = "__getattribute__" in pd.Index.__dict__
original_assert = tm.assert_index_equal
events = []


def traced_getattribute(value, name):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        instruction = next(
            item for item in dis.get_instructions(frame.f_code, show_caches=True) if item.offset == frame.f_lasti
        )
        events.append(
            {
                "line": frame.f_lineno,
                "column": instruction.positions.col_offset,
                "end_column": instruction.positions.end_col_offset,
                "name": name,
                "receiver": type(value).__name__,
                "is_index": isinstance(value, pd.Index),
            }
        )
    return original_getattribute(value, name)


def traced_assert(left, right, *args, **kwargs):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        for (line, start, end), index in argument_positions.items():
            if line == frame.f_lineno:
                value = (left, right)[index]
                events.append(
                    {
                        "line": line,
                        "column": start,
                        "end_column": end,
                        "name": "argument",
                        "receiver": type(value).__name__,
                        "is_index": isinstance(value, pd.Index),
                    }
                )
    return original_assert(left, right, *args, **kwargs)


pd.Index.__getattribute__ = traced_getattribute
tm.assert_index_equal = traced_assert
try:
    tests = test_setops.TestRangeIndexSetOps()
    for dtype in (None, "int64", "uint64"):
        tests.test_intersection_mismatched_dtype(dtype)
    for sort in (None, False):
        for names in ((None, None, None), ("same", "same", "same")):
            tests.test_intersection_empty(sort, names)
    tests.test_difference()
    tests.test_difference_mismatched_step()
    tests.test_symmetric_difference()
finally:
    if had_own_getattribute:
        pd.Index.__getattribute__ = original_getattribute
    else:
        del pd.Index.__getattribute__
    tm.assert_index_equal = original_assert

matches = []
for record in records:
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    name = (
        "argument"
        if record["new_rule"] == "reportArgumentType"
        else record["new_message"].split('attribute "', 1)[1].split('"', 1)[0]
    )
    witnesses = [
        event
        for event in events
        if event["line"] == record["start"]["line"]
        and event["column"] is not None
        and event["end_column"] is not None
        and event["column"] <= start
        and event["end_column"] >= end
        and event["name"] == name
        and event["is_index"]
    ]
    assert witnesses, (record["start"], record["new_message"])
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-range-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "test_invocations": 10,
            "matches": matches,
            "limitation": "Witnesses cover the original tests and selected parameter values, not all inputs.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} diagnostic records with {len(events)} Index accesses; saved {output}")
