import ast
import dis
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pandas._testing as tm
from pandas.tests.indexes.datetimes import test_setops


ROOT = Path(r"Q:\perfbench\projects\pandas")
AUDIT = Path(__file__).with_name("performance-diagnostic-differences.json")
OUT = Path(__file__).with_name("pandas-datetime-runtime.json")
relative = r"pandas\tests\indexes\datetimes\test_setops.py"
test_source = Path(inspect.getsourcefile(test_setops))
source = test_source.read_text(encoding="utf-8")
assert source == (ROOT / relative).read_text(encoding="utf-8")

audit = json.loads(AUDIT.read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["pandas"]["records"]
    if item["kind"] == "added"
    and item["file"] == str(ROOT / relative).casefold()
    and "ndarray[Any, Unknown]" in item["new_message"]
]
assert len(records) == 40
removed_records = [
    item
    for item in audit["projects"]["pandas"]["records"]
    if item["kind"] == "removed"
    and item["file"] == str(ROOT / relative).casefold()
    and 'for class "Index*"' in item["old_message"]
]
assert len(removed_records) == 24

tree = ast.parse(source)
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
    if Path(frame.f_code.co_filename) == test_source:
        instructions = dis.get_instructions(frame.f_code, show_caches=True)
        instruction = next(item for item in instructions if item.offset == frame.f_lasti)
        position = instruction.positions
        events.append(
            {
                "line": frame.f_lineno,
                "column": position.col_offset,
                "end_column": position.end_col_offset,
                "name": name,
                "receiver": type(value).__name__,
                "is_index": isinstance(value, pd.Index),
            }
        )
    return original_getattribute(value, name)


def traced_assert(left, right, *args, **kwargs):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == test_source:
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
    base = test_setops.TestDatetimeIndexSetOps()
    for sort in (None, False):
        base.test_union2(sort)
        for box in (np.array, pd.Series, list):
            base.test_union3(sort, box)
        base.test_union_coverage(sort)
        base.test_union_freq_both_none(sort)
        for tz in (None, "UTC"):
            base.test_intersection(tz, sort)
        test_setops.TestBusinessDatetimeIndex().test_union(sort)
        test_setops.TestBusinessDatetimeIndex().test_union_not_cacheable(sort)
        test_setops.TestCustomDatetimeIndex().test_union(sort)
    base.test_union_freq_infer()
    base.test_intersection2()
    for tz in ("UTC", "US/Eastern"):
        for freq in ("min", "B"):
            base.test_intersection_empty(tz, freq)
    for tz in (None, "Asia/Tokyo", "US/Eastern"):
        base.test_setops_preserve_freq(tz)
    base.test_intersection_non_tick_no_fastpath()
    base.test_dti_intersection()
    test_setops.TestBusinessDatetimeIndex().test_intersection()
    test_setops.TestBusinessDatetimeIndex().test_intersection_bug()
    test_setops.TestCustomDatetimeIndex().test_intersection_bug()
finally:
    if had_own_getattribute:
        pd.Index.__getattribute__ = original_getattribute
    else:
        del pd.Index.__getattribute__
    tm.assert_index_equal = original_assert

def match_record(record):
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    message = record["new_message"] or record["old_message"]
    if (record["new_rule"] or record["old_rule"]) == "reportArgumentType":
        name = "argument"
    else:
        name = message.split('attribute "', 1)[1].split('"', 1)[0]
    matching = [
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
    if not matching:
        raise AssertionError(f"No runtime witness for {record['start']}: {message}")
    return {"record": record, "events": matching}


matches = [match_record(record) for record in records]
removed_matches = [match_record(record) for record in removed_records]

OUT.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "matches": matches,
            "removed_matches": removed_matches,
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(
    f"Verified {len(matches)} added and {len(removed_matches)} removed diagnostic records "
    f"with {len(events)} Index accesses; saved {OUT}"
)
