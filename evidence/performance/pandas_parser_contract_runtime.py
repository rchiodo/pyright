import dis
import csv
import json
import sys
import types
from pathlib import Path

import pandas
import pytest
from pandas.io.parsers.python_parser import FixedWidthFieldParser, PythonParser


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas\pandas")
WHEEL = FILES / "pandas-runtime" / "pandas"
source = Path(PythonParser.__init__.__code__.co_filename)
assert source == WHEEL / "io" / "parsers" / "python_parser.py"
assert source.read_text(encoding="utf-8") == (ROOT / source.relative_to(WHEEL)).read_text(encoding="utf-8")
relative_tests = [
    r"tests\io\parser\test_python_parser_only.py",
    r"tests\io\parser\test_read_fwf.py",
]
for relative in relative_tests:
    assert (ROOT / relative).read_text(encoding="utf-8") == (WHEEL / relative).read_text(encoding="utf-8")
nodeids = [
    str(WHEEL / relative_tests[0]) + "::test_default_separator",
    str(WHEEL / relative_tests[0]) + "::test_encoding_non_utf8_multichar_sep[python-utf-16-::]",
    str(WHEEL / relative_tests[1]) + "::test_basic",
]


def following_store(code, operation, variable, line):
    instructions = list(dis.get_instructions(code))
    matches = [
        instructions[i + 1].offset
        for i, instruction in enumerate(instructions[:-1])
        if instruction.opname == operation
        and instruction.argval == variable
        and instruction.positions.lineno == line
    ]
    assert len(matches) == 1, (code.co_qualname, operation, variable, line, matches)
    return matches[0]


init_code = PythonParser.__init__.__code__
line_code = PythonParser._next_iter_line.__code__
base_code = PythonParser._make_reader.__code__
fixed_code = FixedWidthFieldParser._make_reader.__code__
init_offset = following_store(init_code, "STORE_ATTR", "data", 123)
line_offset = following_store(line_code, "STORE_FAST", "line", 805)
codes = (init_code, line_code, base_code, fixed_code)
active_test = None
returned = {}
assigned = {}
events = []
reports = {}
selected = []


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def on_return(code, offset, value):
    if active_test is None:
        return
    frame = sys._getframe(1)
    caller = frame.f_back
    if caller is None or caller.f_code is not init_code:
        return
    parser = caller.f_locals["self"]
    returned[id(parser)] = {
        "test": active_test,
        "method": code.co_qualname,
        "object_id": id(value),
        "type": type_name(value),
    }


def on_instruction(code, offset):
    if active_test is None:
        return
    frame = sys._getframe(1)
    parser = frame.f_locals.get("self")
    key = id(parser)
    if code is init_code and offset == init_offset:
        actual = object.__getattribute__(parser, "data")
        observed_return = returned.get(key)
        assert observed_return and observed_return["object_id"] == id(actual)
        entry = {
            "test": active_test,
            "parser_type": type_name(parser),
            "reader_type": type_name(actual),
            "reader_method": observed_return["method"],
            "is_csv_reader": isinstance(actual, type(csv.reader([]))),
            "is_generator": isinstance(actual, types.GeneratorType),
            "generator_methods": {
                name: hasattr(actual, name) for name in ("send", "throw", "close")
            },
            "assignment": "same object reread from self.data after assignment",
            "yielded": [],
        }
        assigned[key] = entry
        events.append(entry)
    elif code is line_code and offset == line_offset and key in assigned:
        value = frame.f_locals["line"]
        assigned[key]["yielded"].append(
            {
                "type": type_name(value),
                "element_types": sorted({type_name(element) for element in value})
                if isinstance(value, list)
                else [],
            }
        )


class Monitor:
    def pytest_collection_finish(self, session):
        selected.extend(item.nodeid for item in session.items)

    def pytest_runtest_call(self, item):
        global active_test
        active_test = item.nodeid
        for code in codes:
            mask = (
                sys.monitoring.events.PY_RETURN
                if code in (base_code, fixed_code)
                else sys.monitoring.events.INSTRUCTION
            )
            sys.monitoring.set_local_events(0, code, mask)

    def pytest_runtest_logreport(self, report):
        global active_test
        reports.setdefault(report.nodeid, {})[report.when] = report.outcome
        if report.when == "call":
            for code in codes:
                sys.monitoring.set_local_events(0, code, 0)
            active_test = None


sys.monitoring.use_tool_id(0, "pandas_parser_contracts")
sys.monitoring.register_callback(0, sys.monitoring.events.PY_RETURN, on_return)
sys.monitoring.register_callback(0, sys.monitoring.events.INSTRUCTION, on_instruction)
exit_code = int(
    pytest.main(
        ["-c", str(FILES / "pandas-attribute-batch-pytest.ini"), "-q", "--tb=short", *nodeids],
        plugins=[Monitor()],
    )
)
sys.monitoring.free_tool_id(0)
assert exit_code == 0 and len(selected) == 3
assert all(reports[nodeid]["call"] == "passed" for nodeid in selected)
assert len(events) == 3 and all(event["yielded"] for event in events), events
assert {event["reader_type"] for event in events} == {
    "_csv.reader",
    "builtins.generator",
    "pandas.io.parsers.python_parser.FixedWidthReader",
}
fixed = next(event for event in events if event["reader_type"].endswith(".FixedWidthReader"))
assert not fixed["is_csv_reader"] and not fixed["is_generator"]
assert not any(fixed["generator_methods"].values())
assert all(
    row["type"] == "builtins.list" and row["element_types"] == ["builtins.str"]
    for event in events for row in event["yielded"]
), events
out = {
    "pandas": pandas.__version__,
    "pytest_exit_code": exit_code,
    "selected": selected,
    "reports": reports,
    "events": events,
    "limitations": (
        "Selected tests and inputs only. The monitor reread self.data after assignment "
        "to verify identity with the actual return; line values were captured from the "
        "existing local immediately after next(self.data), without advancing the reader."
    ),
}
(FILES / "pandas-parser-contract-runtime.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Verified parser reader assignment and yielded rows across", len(events), "original tests.")
