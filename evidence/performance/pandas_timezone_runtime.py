import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
import pandas._testing as tm
import pytz
from dateutil.tz import gettz
from pandas.tests.indexes.datetimes import test_timezones

from runtime_record_targets import select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
relative = r"pandas\tests\indexes\datetimes\test_timezones.py"
source_path = Path(inspect.getsourcefile(test_timezones))
source = source_path.read_text(encoding="utf-8")
assert source == (ROOT / relative).read_text(encoding="utf-8")
benchmark = str(ROOT / relative).casefold()
test_names = {
    "test_date_range_localize",
    "test_date_range_localize2",
    "test_dti_tz_nat",
    "test_utc_box_timestamp_and_localize",
    "test_with_tz",
}
tree = ast.parse(source)
owner = next(
    node for node in tree.body
    if isinstance(node, ast.ClassDef) and node.name == "TestDatetimeIndexTimezones"
)
tests = [
    node for node in owner.body
    if isinstance(node, ast.FunctionDef) and node.name in test_names
]
assert len(tests) == len(test_names)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("pandas-timezone", audit["projects"]["pandas"]["records"])
assert len(records) == 21 and all(
    item["file"] == benchmark
    and any(test.lineno <= item["start"]["line"] <= test.end_lineno for test in tests)
    for item in records
)

attribute_expressions = {}
argument_positions = {}
for record in records:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    if record["new_rule"] == "reportArgumentType":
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
        continue
    name = record["new_message"].split('attribute "', 1)[1].split('"', 1)[0]
    nodes = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr == name
        and node.end_lineno == line
        and node.end_col_offset == end
        and node.end_col_offset - len(node.attr) == start
    ]
    assert len(nodes) == 1, record
    expression = ast.fix_missing_locations(ast.Expression(body=copy.deepcopy(nodes[0].value)))
    attribute_expressions[(line, start, end, name)] = compile(expression, str(source_path), "eval")

events = []
original_assert = tm.assert_index_equal
monitoring = sys.monitoring
tool_id = monitoring.DEBUGGER_ID
test_codes = {
    getattr(test_timezones.TestDatetimeIndexTimezones, name).__code__ for name in test_names
}
instructions = {
    code: {instruction.offset: instruction for instruction in dis.get_instructions(code, show_caches=True)}
    for code in test_codes
}


def observe_instruction(code, offset):
    instruction = instructions[code][offset]
    if instruction.opname != "LOAD_ATTR":
        return
    frame = sys._getframe(1)
    for (line, start, end, name), expression in attribute_expressions.items():
        if (
            line != instruction.positions.lineno
            or end != instruction.positions.end_col_offset
            or name != instruction.argval
        ):
            continue
        value = eval(expression, frame.f_globals, frame.f_locals)
        assert isinstance(value, pd.Timestamp) and hasattr(value, name)
        events.append(
            {
                "line": line,
                "column": start,
                "end_column": end,
                "name": name,
                "receiver": type(value).__name__,
            }
        )
def traced_assert(left, right, *args, **kwargs):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == source_path:
        for (line, start, end), index in argument_positions.items():
            if line == frame.f_lineno:
                value = (left, right)[index]
                assert isinstance(value, pd.Index)
                events.append(
                    {
                        "line": line,
                        "column": start,
                        "end_column": end,
                        "name": "argument",
                        "receiver": type(value).__name__,
                    }
                )
    return original_assert(left, right, *args, **kwargs)


tm.assert_index_equal = traced_assert
monitoring.use_tool_id(tool_id, "pandas timezone exact accesses")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe_instruction)
for code in test_codes:
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    tests = test_timezones.TestDatetimeIndexTimezones()
    for unit in ("s", "ms", "us", "ns"):
        tests.test_date_range_localize(unit)
        tests.test_date_range_localize2(unit)
    for tzstr in ("US/Eastern", "dateutil/US/Eastern"):
        tests.test_dti_tz_nat(tzstr)
        tests.test_utc_box_timestamp_and_localize(tzstr)
    for tz in (pytz.timezone("US/Central"), gettz("US/Central")):
        tests.test_with_tz(tz)
finally:
    for code in test_codes:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)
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
        and event["column"] == start
        and event["end_column"] == end
        and event["name"] == name
    ]
    assert witnesses, (record["start"], record["new_message"])
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-timezone-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "test_invocations": 14,
            "matches": matches,
            "limitation": (
                "The opcode trace confirms the original attribute access ran, "
                "then evaluates its receiver expression independently; witnesses "
                "cover these original tests and selected parameters, not all inputs."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} diagnostic records with {len(events)} receiver witnesses; saved {output}")
