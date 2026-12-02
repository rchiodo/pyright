import dis
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from runtime_record_targets import identity


FILES = Path(__file__).parent
PLAN = json.loads((FILES / "pandas-attribute-batch-plan.json").read_text(encoding="utf-8"))
targets = [
    target
    for target in PLAN["targets"]
    if "::BaseGetitemTests::" not in target["nodeid"]
]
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
        self.instructions = {}
        self.selected = []
        sys.monitoring.use_tool_id(self.tool_id, "pandas attribute test witnesses")
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.INSTRUCTION, self.observe)

    def pytest_collection_modifyitems(self, items):
        counts = Counter()
        selected = []
        for item in items:
            base = item.nodeid.split("[", 1)[0]
            if counts[base] >= 2 or item.get_closest_marker("network"):
                continue
            counts[base] += 1
            selected.append(item)
            code = item.function.__code__
            key = (str(Path(code.co_filename).resolve()).casefold(), code.co_name)
            possible = records_by_file_and_function.get(key, [])
            if not possible:
                continue
            positions = {}
            for instruction in dis.get_instructions(code):
                position = instruction.positions
                if instruction.opname != "LOAD_ATTR":
                    continue
                for target in possible:
                    if (
                        instruction.argval == target["attribute"]
                        and position.lineno == target["instruction_line"]
                        and position.col_offset == target["instruction_col"]
                        and position.end_col_offset == target["instruction_end_col"]
                    ):
                        positions.setdefault(instruction.offset, []).append(target)
            if positions:
                self.instructions[code] = positions
                sys.monitoring.set_local_events(self.tool_id, code, sys.monitoring.events.INSTRUCTION)
        items[:] = selected
        self.selected = [item.nodeid for item in selected]

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        self.current_test = item.nodeid
        yield
        self.current_test = None

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.reports[report.nodeid] = {
                "outcome": report.outcome,
                "xfail": bool(getattr(report, "wasxfail", False)),
            }

    def observe(self, code, offset):
        if self.current_test is None:
            return
        targets_at_offset = self.instructions.get(code, {}).get(offset, ())
        if not targets_at_offset:
            return
        frame = sys._getframe(1)
        for target in targets_at_offset:
            name = target["receiver_name"]
            if name in frame.f_locals:
                receiver = frame.f_locals[name]
            elif name in frame.f_globals:
                receiver = frame.f_globals[name]
            else:
                self.observed.append(
                    {"record_identity": target["record_identity"], "test": self.current_test, "missing_receiver": name}
                )
                continue
            try:
                getattr(receiver, target["attribute"])
                present = True
                error = None
            except (AttributeError, TypeError, ValueError) as exc:
                present = False
                error = f"{type(exc).__name__}: {exc}"
            self.observed.append(
                {
                    "record_identity": target["record_identity"],
                    "test": self.current_test,
                    "receiver": type(receiver).__name__,
                    "attribute": target["attribute"],
                    "present": present,
                    "lookup_error": error,
                }
            )

    def close(self):
        for code in self.instructions:
            sys.monitoring.set_local_events(self.tool_id, code, 0)
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.INSTRUCTION, None)
        sys.monitoring.free_tool_id(self.tool_id)


plugin = AttributeWitness()
nodeids = sorted({target["nodeid"] for target in targets})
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
        and event.get("present")
        and plugin.reports.get(event["test"], {}).get("outcome") == "passed"
        and not plugin.reports[event["test"]]["xfail"]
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
    "pytest_exit_code": int(result),
    "selected_test_cases": plugin.selected,
    "reports": plugin.reports,
    "all_events": plugin.observed,
    "matches": matches,
    "unobserved": unobserved,
    "limitations": (
        "Each selected test function ran at most two parameterizations, excluding "
        "network-marked tests. Only successful, non-xfailed test cases with an "
        "instruction event and an existing attribute are used as witnesses. "
        "Receiver lookup uses a simple local or global name; getattr was evaluated "
        "separately. Source equality was checked after newline normalization."
    ),
}
(FILES / "pandas-attribute-batch-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(
    "pytest exit", int(result),
    "selected", len(plugin.selected),
    "reports", Counter(report["outcome"] for report in plugin.reports.values()),
    "matched records", len(matches),
    "unobserved", len(unobserved),
)
