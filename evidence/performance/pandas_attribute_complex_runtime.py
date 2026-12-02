import dis
import importlib
import importlib.util
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from types import CodeType

import numpy as np
import pandas as pd
import pytest


FILES = Path(__file__).parent
PLAN = json.loads(
    (FILES / os.environ.get("PANDAS_ATTRIBUTE_PLAN", "pandas-attribute-complex-plan.json")).read_text(
        encoding="utf-8"
    )
)
only = os.environ.get("PANDAS_ATTRIBUTE_ONLY")
targets = [target for target in PLAN["targets"] if not only or target["function"] == only]
if os.environ.get("PANDAS_COW_MODE") == "true":
    pd.options.mode.copy_on_write = True
elif os.environ.get("PANDAS_COW_MODE") == "warn":
    pd.options.mode.copy_on_write = "warn"
records_by_file_and_function = defaultdict(list)
for target in targets:
    key = (str(Path(target["actual_file"]).resolve()).casefold(), target["function"])
    records_by_file_and_function[key].append(target)


class AttributeWitness:
    def __init__(self):
        self.tool_id = 4
        self.current_test = None
        self.observed = []
        self.reports = {}
        self.collection_failures = []
        self.instructions = {}
        self.producer_offsets = defaultdict(set)
        self.producer_opnames = defaultdict(dict)
        self.call_return_offsets = defaultdict(lambda: defaultdict(list))
        self.producer_values = {}
        self.assignment_offsets = defaultdict(lambda: defaultdict(list))
        self.assignment_values = {}
        self.pending = {}
        self.selected = []
        self.registered_codes = set()
        sys.monitoring.use_tool_id(self.tool_id, "pandas exact attribute witnesses")
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.INSTRUCTION, self.observe_instruction)
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.PY_RETURN, self.observe_return)
        sys.monitoring.set_events(self.tool_id, sys.monitoring.events.PY_RETURN)
        for target in targets:
            if not target.get("instrument_module"):
                continue
            value = importlib.import_module(target["instrument_module"])
            for name in target["instrument_qualname"].split("."):
                value = getattr(value, name)
            code = value.__code__
            key = (str(Path(code.co_filename).resolve()).casefold(), code.co_name)
            expected_key = (str(Path(target["actual_file"]).resolve()).casefold(), target["function"])
            assert key == expected_key, (key, expected_key)
            self.register_code(code, records_by_file_and_function[key])

    def register_code(self, code, possible):
        if code in self.registered_codes:
            return
        self.registered_codes.add(code)
        instructions = list(dis.get_instructions(code))
        positions = {}
        for index, instruction in enumerate(instructions):
            position = instruction.positions
            if instruction.opname in {"BINARY_SUBSCR", "BINARY_SLICE"}:
                for target in possible:
                    if (
                        target["assignment_value_kind"] == "Subscript"
                        and [position.lineno, position.col_offset, position.end_lineno, position.end_col_offset]
                        == target["assignment_value_position"]
                    ):
                        self.assignment_offsets[code][instruction.offset].append(target["record_identity"])
            if instruction.opname not in {"LOAD_ATTR", "STORE_ATTR"} or index == 0:
                continue
            for target in possible:
                expected_op = "LOAD_ATTR" if target["operation"] == "access" else "STORE_ATTR"
                if (
                    instruction.opname == expected_op
                    and instruction.argval == target["attribute"]
                    and position.lineno == target["instruction_line"]
                    and position.col_offset == target["instruction_col"]
                    and position.end_col_offset == target["instruction_end_col"]
                ):
                    previous = instructions[index - 1]
                    following = instructions[index + 1]
                    positions.setdefault(instruction.offset, []).append((target, previous, following.offset))
                    if target["receiver_name"] is None:
                        self.producer_offsets[code].add(previous.offset)
                        self.producer_opnames[code][previous.offset] = previous.opname
                        if previous.opname == "CALL" and target.get("receiver_call_name"):
                            for return_offset in range(previous.offset, instruction.offset, 2):
                                self.call_return_offsets[code][return_offset].append(
                                    (previous.offset, target["receiver_call_name"])
                                )
        if positions:
            self.instructions[code] = positions
            sys.monitoring.set_local_events(self.tool_id, code, sys.monitoring.events.INSTRUCTION)
        for value in code.co_consts:
            if isinstance(value, CodeType):
                self.register_code(value, possible)

    def pytest_collection_modifyitems(self, items):
        counts = Counter()
        selected = []
        for item in items:
            base = item.nodeid.split("[", 1)[0]
            if os.environ.get("PANDAS_ATTRIBUTE_FOCUSED") and hasattr(item, "callspec"):
                params = item.callspec.params
                if item.originalname == "test_td64arr_div_numeric_array" and params.get("box_with_array") is not pd.DataFrame:
                    continue
                if item.originalname == "test_categorical_transformers" and not (
                    params.get("transformation_func") == "ngroup" and params.get("sort") is False
                ):
                    continue
                if item.originalname == "test_merge_combinations" and not (
                    params.get("how") == "left" and params.get("right_unique") is False
                ):
                    continue
                if item.originalname == "test_read_datetime_multiindex" and params.get("engine_and_read_ext") != (
                    "openpyxl",
                    ".xlsx",
                ):
                    continue
            if counts[base] >= 3 or item.get_closest_marker("network"):
                continue
            counts[base] += 1
            selected.append(item)
            code = item.function.__code__
            key = (str(Path(code.co_filename).resolve()).casefold(), code.co_name)
            possible = records_by_file_and_function.get(key, [])
            if not possible:
                continue
            self.register_code(code, possible)
        items[:] = selected
        self.selected = [item.nodeid for item in selected]

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        self.current_test = item.nodeid
        yield
        self.current_test = None
        self.producer_values.clear()
        self.assignment_values.clear()
        self.pending.clear()

    def pytest_runtest_logreport(self, report):
        self.reports.setdefault(report.nodeid, {})[report.when] = {
            "outcome": report.outcome,
            "xfail": bool(getattr(report, "wasxfail", False)),
            "failure": str(report.longrepr) if report.failed else None,
        }

    def pytest_collectreport(self, report):
        if report.failed:
            self.collection_failures.append(str(report.longrepr))

    def observe_return(self, code, offset, value):
        if self.current_test is None:
            return
        frame = sys._getframe(1)
        caller = frame.f_back
        if (
            caller
            and self.producer_opnames.get(caller.f_code, {}).get(caller.f_lasti)
            in {"BINARY_SUBSCR", "BINARY_SLICE"}
            and code.co_name == "__getitem__"
        ):
            self.producer_values[(id(caller), caller.f_lasti)] = (value, "actual Python __getitem__ return")
        if caller:
            for producer, call_name in self.call_return_offsets.get(caller.f_code, {}).get(caller.f_lasti, ()):
                if code.co_name == call_name:
                    self.producer_values[(id(caller), producer)] = (value, "actual Python method return")
        if caller and code.co_name == "__getitem__":
            for record_id in self.assignment_offsets.get(caller.f_code, {}).get(caller.f_lasti, ()):
                self.assignment_values[(id(caller), record_id)] = value

    def observe_instruction(self, code, offset):
        if self.current_test is None:
            return
        frame = sys._getframe(1)
        frame_id = id(frame)
        for event, expected_next in self.pending.pop(frame_id, []):
            event["completed"] = offset == expected_next
        if offset in self.producer_offsets.get(code, ()):
            self.producer_values.pop((frame_id, offset), None)
        for record_id in self.assignment_offsets.get(code, {}).get(offset, ()):
            self.assignment_values.pop((frame_id, record_id), None)
        used_producers = set()
        for target, previous, following in self.instructions.get(code, {}).get(offset, ()):
            name = target["receiver_name"]
            if name is not None and name in frame.f_locals:
                receiver = frame.f_locals[name]
                source = "local"
            elif name is not None and name in frame.f_globals:
                receiver = frame.f_globals[name]
                source = "global"
            elif (
                name is None
                and previous.opname in {"LOAD_FAST", "LOAD_FAST_CHECK", "LOAD_DEREF", "LOAD_NAME"}
                and previous.argval in frame.f_locals
            ):
                receiver = frame.f_locals[previous.argval]
                source = "actual rewritten temporary"
            elif name is None and (frame_id, previous.offset) in self.producer_values:
                receiver, source = self.producer_values[(frame_id, previous.offset)]
                used_producers.add(previous.offset)
            elif (
                name is None
                and target.get("receiver_instance_dict_owner") in frame.f_locals
                and type(frame.f_locals[target["receiver_instance_dict_owner"]]).__getattribute__
                is object.__getattribute__
            ):
                receiver = vars(frame.f_locals[target["receiver_instance_dict_owner"]])
                source = "same instance __dict__ reread"
            elif (
                name is None
                and previous.opname == "BINARY_SUBSCR"
                and target.get("builtin_sequence_name") in frame.f_locals
                and type(frame.f_locals[target["builtin_sequence_name"]]) in (list, tuple)
            ):
                sequence = frame.f_locals[target["builtin_sequence_name"]]
                receiver = sequence[target["builtin_sequence_index"]]
                source = "repeated built-in sequence lookup"
            else:
                self.observed.append(
                    {
                        "record_identity": target["record_identity"],
                        "test": self.current_test,
                        "unobserved_receiver": target["receiver_expression"],
                        "previous_instruction": previous.opname,
                    }
                )
                continue
            event = {
                "record_identity": target["record_identity"],
                "test": self.current_test,
                "receiver": type(receiver).__name__,
                "receiver_module": type(receiver).__module__,
                "receiver_source": source,
                "attribute": target["attribute"],
                "operation": target["operation"],
                "completed": False,
            }
            value_key = (frame_id, target["record_identity"])
            if value_key in self.assignment_values:
                assigned = self.assignment_values.pop(value_key)
                event["assigned_value_type"] = type(assigned).__name__
                event["assigned_value_module"] = type(assigned).__module__
            self.observed.append(event)
            self.pending.setdefault(frame_id, []).append((event, following))
        for producer in used_producers:
            self.producer_values.pop((frame_id, producer), None)

    def close(self):
        sys.monitoring.set_events(self.tool_id, 0)
        for code in self.instructions:
            sys.monitoring.set_local_events(self.tool_id, code, 0)
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.INSTRUCTION, None)
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.PY_RETURN, None)
        sys.monitoring.free_tool_id(self.tool_id)


plugin = AttributeWitness()
nodeids = sorted({target["nodeid"] for target in targets})
unavailable = []
if importlib.util.find_spec("tables") is None:
    unavailable = [nodeid for nodeid in nodeids if r"\io\pytables\test_store.py" in nodeid]
    nodeids = [nodeid for nodeid in nodeids if nodeid not in unavailable]
try:
    result = pytest.main(
        [
            "-q",
            "-c",
            str(FILES / "pandas-attribute-batch-pytest.ini"),
            "-p",
            "no:cacheprovider",
            "--disable-warnings",
            "--continue-on-collection-errors",
            "--tb=short",
            *nodeids,
        ],
        plugins=[plugin],
    )
finally:
    plugin.close()

matches, unobserved = [], []
for target in targets:
    witnesses = [
        event
        for event in plugin.observed
        if event["record_identity"] == target["record_identity"]
        and event.get("completed")
        and plugin.reports.get(event["test"], {}).get("call", {}).get("outcome") == "passed"
        and not plugin.reports[event["test"]]["call"]["xfail"]
    ]
    if witnesses:
        matches.append({"record": target["record"], "events": witnesses})
    else:
        unobserved.append(target["record"])

output = {
    "python": sys.version,
    "pandas": pd.__version__,
    "numpy": np.__version__,
    "pandas_path": str(Path(pd.__file__).resolve()),
    "copy_on_write": str(pd.options.mode.copy_on_write),
    "pytest_exit_code": int(result),
    "selected_test_cases": plugin.selected,
    "reports": plugin.reports,
    "collection_failures": plugin.collection_failures,
    "unavailable_test_cases": unavailable,
    "all_events": plugin.observed,
    "matches": matches,
    "unobserved": unobserved,
    "limitations": (
        "Each selected test function ran at most three parameterizations, excluding "
        "network-marked tests. Non-name receivers come from pytest's rewritten "
        "temporary or the actual preceding Python call or subscript return, except "
        "that a built-in list or tuple lookup may be repeated immediately. Calls "
        "implemented wholly in C may be unobserved. "
        "Only successful, non-xfailed test cases with a completed attribute "
        "instruction are used as witnesses. Source equality normalized line endings."
    ),
}
(FILES / os.environ.get("PANDAS_ATTRIBUTE_OUTPUT", "pandas-attribute-complex-runtime.json")).write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(
    "pytest exit", int(result),
    "selected", len(plugin.selected),
    "call reports", Counter(
        phases.get("call", {}).get("outcome", phases.get("setup", {}).get("outcome"))
        for phases in plugin.reports.values()
    ),
    "matched records", len(matches),
    "unobserved", len(unobserved),
)
