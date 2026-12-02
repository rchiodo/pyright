import ast
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests.indexes.datetimes import test_join

from runtime_record_targets import select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
relative = r"pandas\tests\indexes\datetimes\test_join.py"
source_path = Path(inspect.getsourcefile(test_join))
source = source_path.read_text(encoding="utf-8")
assert source == (ROOT / relative).read_text(encoding="utf-8")
benchmark = str(ROOT / relative).casefold()
test_names = {"test_join_utc_convert", "test_outer_join", "test_join_preserves_freq"}
tree = ast.parse(source)
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TestJoin")
tests = [
    node for node in owner.body
    if isinstance(node, ast.FunctionDef) and node.name in test_names
]
assert len(tests) == len(test_names)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("pandas-join", audit["projects"]["pandas"]["records"])
assert all(
    item["file"] == benchmark
    and any(test.lineno <= item["start"]["line"] <= test.end_lineno for test in tests)
    for item in records
)
added = [item for item in records if item["kind"] == "added"]
removed = [item for item in records if item["kind"] == "removed"]
assert len(added) == 19 and len(removed) == 2
assert all(item["new_rule"] in {"reportCallIssue", "reportArgumentType", "reportAttributeAccessIssue"} for item in added)

original_getattribute = pd.Index.__getattribute__
had_own_getattribute = "__getattribute__" in pd.Index.__dict__
original_join = pd.Index.join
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
                "receiver_is_index": isinstance(value, pd.Index),
            }
        )
    return original_getattribute(value, name)


def traced_join(value, other, *args, **kwargs):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        start, end = current_position(frame)
        events.append(
            {
                "line": frame.f_lineno,
                "column": start,
                "end_column": end,
                "name": "join_call",
                "receiver": type(value).__name__,
                "receiver_is_index": isinstance(value, pd.Index),
                "argument": type(other).__name__,
                "argument_is_index": isinstance(other, pd.Index),
            }
        )
    return original_join(value, other, *args, **kwargs)


pd.Index.__getattribute__ = traced_getattribute
pd.Index.join = traced_join
try:
    tests = test_join.TestJoin()
    for how in ("inner", "outer", "left", "right"):
        tests.test_join_utc_convert(how)
    for freq in ("B", "C"):
        tests.test_outer_join(freq)
    for tz in (None, "US/Pacific"):
        tests.test_join_preserves_freq(tz)
finally:
    pd.Index.join = original_join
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
        and event["receiver_is_index"]
        and (kind != "join_call" or event["argument_is_index"])
    ]
    assert witnesses, (record["start"], record["new_message"] or record["old_message"])
    return {"record": record, "events": witnesses}


matches = [matches_for(record, "join_call") for record in added]
removed_matches = [matches_for(record, "freq") for record in removed]
output = FILES / "pandas-join-runtime.json"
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
print(f"Verified {len(matches)} added and {len(removed_matches)} removed messages; saved {output}")
