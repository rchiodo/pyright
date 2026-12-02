import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(r"Q:\src\primer-cmp\base\projects\pytensor").resolve()
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / r"pytensor\scan\basic.py"
REBUILD = ROOT / r"pytensor\compile\rebuild.py"
TESTS = ROOT / r"tests\scan\test_basic.py"
sys.path.insert(0, str(ROOT))
sys.path.append(str(Path(r"Q:\src\primer-cmp\base\projects\xarray")))
sys.path.append(str(HERE / "xarray-runtime-deps"))
os.environ["PYTENSOR_FLAGS"] = f"cxx=,base_compiledir={HERE / 'pytensor-compiled'}"
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True
os.chdir(ROOT)

import numpy as np
import pytest
import pytensor
import pytensor.tensor as pt
from pytensor.compile.rebuild import construct_function_ins_and_outs


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def test_name(frame):
    while frame is not None:
        if frame.f_code.co_filename.casefold() == str(TESTS).casefold() and frame.f_code.co_name.startswith("test_"):
            return frame.f_code.co_name
        frame = frame.f_back
    return None


events = []


def trace_lines(frame, event, result):
    if event != "line" or frame.f_lineno not in (841, 875, 896, 907):
        return trace_lines
    local = frame.f_locals
    if frame.f_lineno == 841:
        value = local["outputs"]
    elif frame.f_lineno == 875:
        value = local["dummy_outs"]
    else:
        value = local["dummy_outputs"]
    events.append(
        {
            "test": test_name(frame),
            "line": frame.f_lineno,
            "type": type_name(value),
            "length": len(value) if isinstance(value, (list, tuple)) else None,
            "item_types": [type_name(item) for item in value] if isinstance(value, (list, tuple)) else None,
            "as_while": local["as_while"],
            "outs_info_empty": local["outs_info"] == [],
        }
    )
    return trace_lines


def trace_calls(frame, event, result):
    if event == "call" and frame.f_code.co_filename.casefold() == str(SOURCE).casefold() and frame.f_code.co_name == "scan":
        return trace_lines
    return None


class TestRecorder:
    def __init__(self):
        self.outcomes = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.outcomes[report.nodeid] = report.outcome


test_nodes = [
    r"tests\scan\test_basic.py::TestScan::test_clone",
    r"tests\scan\test_basic.py::TestScan::test_output_only",
    r"tests\scan\test_basic.py::TestScan::test_backwards",
    r"tests\scan\test_basic.py::TestScan::test_output_padding",
    r"tests\scan\test_basic.py::TestScan::test_while",
    r"tests\scan\test_basic.py::TestScan::test_only_shared_no_input_no_output",
]
recorder = TestRecorder()
sys.settrace(trace_calls)
try:
    result = pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider", *test_nodes], plugins=[recorder])
finally:
    sys.settrace(None)
assert result == 0 and len(recorder.outcomes) == len(test_nodes), recorder.outcomes
assert set(recorder.outcomes.values()) == {"passed"}, recorder.outcomes
for line in (841, 875, 896, 907):
    assert any(event["line"] == line for event in events), line
assert all(event["type"] == "builtins.list" for event in events if event["line"] in (875, 896, 907))
assert any(event["line"] == 896 and event["as_while"] for event in events)
assert any(event["line"] == 841 and event["type"] != "builtins.list" for event in events)

x = pt.scalar("x")
single = construct_function_ins_and_outs([x], x + 1)[1]
multiple = construct_function_ins_and_outs([x], [x + 1])[1]
assert isinstance(multiple, list) and len(multiple) == 1
try:
    len(single)
except TypeError as error:
    scalar_length = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Expected len on a scalar output variable to fail")

paths = (SOURCE, REBUILD, TESTS)
output = {
    "python": sys.version,
    "executable": sys.executable,
    "numpy": np.__version__,
    "pytensor": pytensor.__version__,
    "project_revision": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
    "project_status": subprocess.check_output(["git", "-C", str(ROOT), "--no-pager", "status", "--short"], text=True),
    "source_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths},
    "pytest_arguments": ["-q", "-o", "addopts=", "-p", "no:cacheprovider", *test_nodes],
    "pytest_result": int(result),
    "test_outcomes": recorder.outcomes,
    "events": events,
    "direct_helper_controls": {
        "single_type": type_name(single),
        "single_length_error": scalar_length,
        "list_type": type_name(multiple),
        "list_length": len(multiple),
    },
    "limitations": [
        "The scalar helper input is an explicit direct control, not a value observed on the scan path.",
        "The original tests and controls exercise selected supported paths, not all custom subclasses or user functions.",
    ],
}
target = HERE / "pytensor-scan-output-runtime.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Traced", len(events), "scan events; saved", target)
