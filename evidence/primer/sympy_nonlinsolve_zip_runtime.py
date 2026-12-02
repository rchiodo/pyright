import hashlib
import json
import os
import sys
import types
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\solvers\solveset.py"
TEST = ROOT / r"sympy\solvers\tests\test_solveset.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import FiniteSet, exp, nonlinsolve, sqrt, symbols
from sympy.core.containers import Tuple


events = []
active_case = None


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def local_trace(frame, event, result):
    if event == "line" and frame.f_lineno == 4124:
        solutions = frame.f_locals["subs_res"]
        keys = frame.f_locals["symbols"]
        events.append({
            "case": active_case,
            "keys_type": type_name(keys),
            "solution_set_type": type_name(solutions),
            "keys": [str(item) for item in keys],
            "solutions": [{
                "type": type_name(sol),
                "is_sympy_tuple": isinstance(sol, Tuple),
                "elements": [str(item) for item in sol],
                "pairs": [[str(a), str(b)] for a, b in zip(keys, sol)],
            } for sol in solutions.args],
        })
    return local_trace


def trace(frame, event, result):
    if (
        event == "call"
        and frame.f_code.co_filename.casefold() == str(SOURCE).casefold()
        and frame.f_code.co_name == "nonlinsolve"
    ):
        return local_trace
    return None


tests = [
    str(TEST) + "::test_nonlinsolve_radical",
    str(TEST) + "::test_nonlinsolve_using_substitution",
    str(TEST) + "::test_nonlinsolve_complex",
]
active_case = "original_tests"
sys.settrace(trace)
try:
    result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert result == 0

x, y, z = symbols("x y z")
examples = [
    ("radical_and_free", [sqrt(y) - x - z, y - 1], [x, y, z]),
    ("radical_and_exponential", [sqrt(y) - x, exp(y) - 1], [x, y]),
]
constructed = {}
for label, system, variables in examples:
    active_case = label
    sys.settrace(trace)
    try:
        try:
            outcome = nonlinsolve(system, variables)
        except AttributeError as error:
            constructed[label] = {"exception": type_name(error), "message": str(error)}
        else:
            constructed[label] = {"type": type_name(outcome), "value": str(outcome)}
    finally:
        sys.settrace(None)
assert isinstance(nonlinsolve([x - 1, y - 2], [x, y]), FiniteSet)

output = {
    "python": sys.version,
    "executable": sys.executable,
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "test_sha256": hashlib.sha256(TEST.read_bytes()).hexdigest(),
    "tests": tests,
    "pytest_exit_code": int(result),
    "events": events,
    "constructed": constructed,
    "limits": [
        "Only selected original tests and constructed examples ran.",
        "A synthetic version module supplies missing generated metadata.",
        "Successful witnessed solutions do not establish all custom-input behavior.",
    ],
}
(HERE / "sympy-nonlinsolve-zip-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Observed target events:", len(events), flush=True)
