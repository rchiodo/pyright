import dis
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pandas._testing.asserters import assert_index_equal


FILES = Path(__file__).parent
PLAN = json.loads((FILES / "pandas-index-equality-plan.json").read_text(encoding="utf-8"))
only = os.environ.get("PANDAS_INDEX_EQUAL_ONLY")
targets = [target for target in PLAN["targets"] if not only or target["function"] == only]
by_caller = defaultdict(list)
for target in targets:
    key = (str(Path(target["actual_file"]).resolve()).casefold(), target["function"])
    by_caller[key].append(target)


class IndexEqualityWitness:
    def __init__(self):
        self.tool_id = 4
        self.current_test = None
        self.events = []
        self.reports = {}
        self.collection_failures = []
        self.selected = []
        self.offsets = {}
        sys.monitoring.use_tool_id(self.tool_id, "pandas Index equality arguments")
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.PY_START, self.observe_start)
        sys.monitoring.set_events(self.tool_id, sys.monitoring.events.PY_START)

    def pytest_collection_modifyitems(self, items):
        counts = Counter()
        selected = []
        for item in items:
            base = item.nodeid.split("[", 1)[0]
            if counts[base] >= 3 or item.get_closest_marker("network"):
                continue
            counts[base] += 1
            selected.append(item)
        items[:] = selected
        self.selected = [item.nodeid for item in selected]

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        self.current_test = item.nodeid
        yield
        self.current_test = None

    def pytest_runtest_logreport(self, report):
        self.reports.setdefault(report.nodeid, {})[report.when] = {
            "outcome": report.outcome,
            "xfail": bool(getattr(report, "wasxfail", False)),
            "failure": str(report.longrepr) if report.failed else None,
        }

    def pytest_collectreport(self, report):
        if report.failed:
            self.collection_failures.append(str(report.longrepr))

    def caller_offsets(self, code):
        if code in self.offsets:
            return self.offsets[code]
        key = (str(Path(code.co_filename).resolve()).casefold(), code.co_name)
        possible = by_caller.get(key, [])
        offsets = defaultdict(list)
        instructions = list(dis.get_instructions(code))
        for index, instruction in enumerate(instructions[:-1]):
            if instruction.opname != "CALL":
                continue
            position = instruction.positions
            actual = [position.lineno, position.col_offset, position.end_lineno, position.end_col_offset]
            for target in possible:
                if actual == target["call_position"]:
                    for offset in range(instruction.offset, instructions[index + 1].offset, 2):
                        offsets[offset].append(target)
        self.offsets[code] = offsets
        return offsets

    def observe_start(self, code, offset):
        if self.current_test is None or code is not assert_index_equal.__code__:
            return
        frame = sys._getframe(1)
        caller = frame.f_back
        if caller is None:
            return
        for target in self.caller_offsets(caller.f_code).get(caller.f_lasti, ()):
            value = frame.f_locals[target["parameter"]]
            self.events.append(
                {
                    "record_identity": target["record_identity"],
                    "test": self.current_test,
                    "parameter": target["parameter"],
                    "actual_type": type(value).__name__,
                    "actual_module": type(value).__module__,
                    "is_index": isinstance(value, pd.Index),
                    "caller_offset": caller.f_lasti,
                    "callee": "pandas._testing.asserters.assert_index_equal",
                }
            )

    def close(self):
        sys.monitoring.set_events(self.tool_id, 0)
        sys.monitoring.register_callback(self.tool_id, sys.monitoring.events.PY_START, None)
        sys.monitoring.free_tool_id(self.tool_id)


plugin = IndexEqualityWitness()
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
        event for event in plugin.events
        if event["record_identity"] == target["record_identity"]
        and event["is_index"]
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
    "pytest_exit_code": int(result),
    "selected_test_cases": plugin.selected,
    "reports": plugin.reports,
    "collection_failures": plugin.collection_failures,
    "all_events": plugin.events,
    "matches": matches,
    "unobserved": unobserved,
    "limitations": (
        "Each selected test function ran at most three parameterizations, excluding network-marked tests. "
        "The monitor captured actual bound arguments at entry to assert_index_equal and associated them "
        "with the original call instruction. Only passing, non-xfailed test cases with an Index argument "
        "are used as witnesses. Source equality normalized line endings."
    ),
}
(FILES / os.environ.get("PANDAS_INDEX_EQUAL_OUTPUT", "pandas-index-equality-runtime.json")).write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(
    "pytest exit", int(result), "selected", len(plugin.selected),
    "call reports", Counter(
        phases.get("call", {}).get("outcome", phases.get("setup", {}).get("outcome"))
        for phases in plugin.reports.values()
    ),
    "matched records", len(matches), "unobserved", len(unobserved),
)
