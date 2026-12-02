import ast
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
import pandas._testing as tm
from pandas.tests.indexes.datetimes import test_indexing as datetime_tests
from pandas.tests.indexes.period import test_indexing as period_tests
from pandas.tests.indexes.timedeltas import test_indexing as timedelta_tests


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (period_tests, r"pandas\tests\indexes\period\test_indexing.py"),
    (datetime_tests, r"pandas\tests\indexes\datetimes\test_indexing.py"),
    (timedelta_tests, r"pandas\tests\indexes\timedeltas\test_indexing.py"),
)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = []
argument_positions = {}
source_paths = {}
for test_module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(test_module))
    source = source_path.read_text(encoding="utf-8")
    benchmark = ROOT / relative
    assert source == benchmark.read_text(encoding="utf-8")
    source_paths[str(source_path)] = str(benchmark).casefold()
    tree = ast.parse(source)
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TestGetItem")
    tests = [
        node for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name in {"test_getitem", "test_getitem_slice_keeps_name"}
    ]
    assert len(tests) == 2
    selected = [
        item
        for item in audit["projects"]["pandas"]["records"]
        if item["file"] == str(benchmark).casefold()
        and item["new_message"]
        and "ndarray[Any, Unknown]" in item["new_message"]
        and any(test.lineno <= item["start"]["line"] <= test.end_lineno for test in tests)
    ]
    records.extend(selected)
    for record in selected:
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
        argument_positions[(str(source_path), line, start, end)] = positions[0]
assert len(records) == 31

original_getattribute = pd.Index.__getattribute__
had_own_getattribute = "__getattribute__" in pd.Index.__dict__
original_assert = tm.assert_index_equal
events = []


def traced_getattribute(value, name):
    frame = sys._getframe(1)
    source = frame.f_code.co_filename
    if source in source_paths:
        instruction = next(
            item for item in dis.get_instructions(frame.f_code, show_caches=True) if item.offset == frame.f_lasti
        )
        events.append(
            {
                "file": source_paths[source],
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
    source = frame.f_code.co_filename
    if source in source_paths:
        for (file, line, start, end), index in argument_positions.items():
            if file == source and line == frame.f_lineno:
                value = (left, right)[index]
                events.append(
                    {
                        "file": source_paths[source],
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
    period = period_tests.TestGetItem()
    period.test_getitem_slice_keeps_name()
    period.test_getitem()
    dates = datetime_tests.TestGetItem()
    dates.test_getitem_slice_keeps_name()
    for tz in (None, "Asia/Tokyo"):
        dates.test_getitem(tz)
    delta = timedelta_tests.TestGetItem()
    delta.test_getitem_slice_keeps_name()
    delta.test_getitem()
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
        if event["file"] == record["file"]
        and event["line"] == record["start"]["line"]
        and event["column"] is not None
        and event["end_column"] is not None
        and event["column"] <= start
        and event["end_column"] >= end
        and event["name"] == name
        and event["is_index"]
    ]
    assert witnesses, (record["file"], record["start"], record["new_message"])
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-indexing-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "test_invocations": 7,
            "matches": matches,
            "limitation": "Witnesses cover the original tests and selected parameter values, not all inputs.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} diagnostic records with {len(events)} Index accesses; saved {output}")
