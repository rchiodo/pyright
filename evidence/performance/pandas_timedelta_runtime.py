import ast
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests.indexes.timedeltas import test_setops

from runtime_record_targets import select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
relative = r"pandas\tests\indexes\timedeltas\test_setops.py"
source_path = Path(inspect.getsourcefile(test_setops))
source = source_path.read_text(encoding="utf-8")
assert source == (ROOT / relative).read_text(encoding="utf-8")
benchmark = str(ROOT / relative).casefold()
test_names = {
    "test_union_sort_false",
    "test_union_coverage",
    "test_union_freq_infer",
    "test_intersection_bug_1708",
    "test_intersection",
    "test_intersection_non_monotonic",
}
tree = ast.parse(source)
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TestTimedeltaIndex")
tests = [
    node for node in owner.body
    if isinstance(node, ast.FunctionDef) and node.name in test_names
]
assert len(tests) == len(test_names)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("pandas-timedelta", audit["projects"]["pandas"]["records"])
assert all(
    item["file"] == benchmark
    and any(test.lineno <= item["start"]["line"] <= test.end_lineno for test in tests)
    for item in records
)
current = [item for item in records if item["new_message"]]
removed = [item for item in records if item["kind"] == "removed"]
assert len(current) == 8 and len(removed) == 6

original_getattribute = pd.Index.__getattribute__
had_own_getattribute = "__getattribute__" in pd.Index.__dict__
original_fast_union = pd.TimedeltaIndex._can_fast_union
had_own_fast_union = "_can_fast_union" in pd.TimedeltaIndex.__dict__
events = []


def current_position(frame):
    instruction = next(
        item for item in dis.get_instructions(frame.f_code, show_caches=True) if item.offset == frame.f_lasti
    )
    return instruction.positions.col_offset, instruction.positions.end_col_offset


def traced_getattribute(value, name):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        start, end = current_position(frame)
        events.append(
            {
                "line": frame.f_lineno,
                "column": start,
                "end_column": end,
                "name": name,
                "receiver": type(value).__name__,
                "valid": isinstance(value, pd.Index),
            }
        )
    return original_getattribute(value, name)


def traced_fast_union(value, other):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        start, end = current_position(frame)
        events.append(
            {
                "line": frame.f_lineno,
                "column": start,
                "end_column": end,
                "name": "fast_union_call",
                "receiver": type(other).__name__,
                "valid": isinstance(other, pd.TimedeltaIndex),
            }
        )
    return original_fast_union(value, other)


pd.Index.__getattribute__ = traced_getattribute
pd.TimedeltaIndex._can_fast_union = traced_fast_union
try:
    tests = test_setops.TestTimedeltaIndex()
    tests.test_union_sort_false()
    tests.test_union_coverage()
    tests.test_union_freq_infer()
    tests.test_intersection_bug_1708()
    for sort in (None, False):
        rng = pd.timedelta_range("1 day", periods=5, freq="h", name="idx")
        expected = pd.timedelta_range("1 day", periods=4, freq="h", name="idx")
        tests.test_intersection(rng, expected, sort)
    rng = pd.TimedeltaIndex(["5 hour", "2 hour", "4 hour", "9 hour"], name="idx")
    expected = pd.TimedeltaIndex(["2 hour", "4 hour"], name="idx")
    tests.test_intersection_non_monotonic(rng, expected, None)
    base = pd.TimedeltaIndex(["1 hour", "2 hour", "4 hour", "3 hour"], name="idx")
    tests.test_intersection_non_monotonic(base[::-1], base, None)
finally:
    if had_own_fast_union:
        pd.TimedeltaIndex._can_fast_union = original_fast_union
    else:
        del pd.TimedeltaIndex._can_fast_union
    if had_own_getattribute:
        pd.Index.__getattribute__ = original_getattribute
    else:
        del pd.Index.__getattribute__


def matches_for(record, kind):
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    witnesses = [
        event
        for event in events
        if event["line"] == record["start"]["line"]
        and event["column"] is not None
        and event["end_column"] is not None
        and event["column"] <= start
        and event["end_column"] >= end
        and event["name"] == kind
        and event["valid"]
    ]
    assert witnesses, (record["start"], record["new_message"] or record["old_message"])
    return {"record": record, "events": witnesses}


matches = []
for record in current:
    name = (
        "fast_union_call"
        if record["new_rule"] == "reportArgumentType"
        else record["new_message"].split('attribute "', 1)[1].split('"', 1)[0]
    )
    matches.append(matches_for(record, name))
removed_matches = [matches_for(record, "freq") for record in removed]
output = FILES / "pandas-timedelta-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "test_invocations": 8,
            "matches": matches,
            "removed_matches": removed_matches,
            "limitation": "Witnesses cover the original tests and selected parameter values, not all inputs.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} current and {len(removed_matches)} removed messages; saved {output}")
