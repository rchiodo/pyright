import hashlib
import json
import os
import runpy
import sys
import types
import warnings
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
DEPS = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files\sympy-matchpy-dependencies")
SOURCES = {
    "matchpy": ROOT / r"sympy\utilities\matchpy_connector.py",
    "fourier": ROOT / r"sympy\series\fourier.py",
    "limits": ROOT / r"sympy\concrete\expr_with_limits.py",
    "relational": ROOT / r"sympy\core\relational.py",
}
TESTS = [
    ROOT / r"sympy\utilities\tests\test_matchpy_connector.py",
    ROOT / r"sympy\series\tests\test_fourier.py",
    ROOT / r"sympy\concrete\tests\test_sums_products.py",
    ROOT / r"sympy\core\tests\test_relational.py",
]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(DEPS))
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import matchpy
import pytest
from sympy import Basic, Sum, pi, sin, symbols
from sympy.core.expr import Expr
from sympy.core.sympify import _sympify
from sympy.series.fourier import FiniteFourierSeries, FourierSeries, fourier_series


events = []
pending = {}
case = None


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def local_trace(frame, event, result):
    if event != "line":
        return local_trace
    filename = frame.f_code.co_filename.casefold()
    line = frame.f_lineno
    if filename == str(SOURCES["matchpy"]).casefold():
        if line == 292:
            pending[id(frame)] = frame.f_locals["expr"]
        elif line == 293 and id(frame) in pending:
            original = pending.pop(id(frame))
            current = frame.f_locals["expr"]
            events.append({"kind": "matchpy", "case": case, "type": type_name(original),
                           "is_expr": isinstance(original, Expr), "same_object": original is current})
    elif filename == str(SOURCES["fourier"]).casefold() and line == 604:
        events.append({"kind": "fourier", "case": case,
                       "function_type": type_name(frame.f_locals["self"].function),
                       "function_is_expr": isinstance(frame.f_locals["self"].function, Expr),
                       "other_type": type_name(frame.f_locals["other"])})
    elif filename == str(SOURCES["limits"]).casefold() and line == 556:
        value = frame.f_locals["function"]
        events.append({"kind": "limits", "case": case, "type": type_name(value),
                       "is_expr": isinstance(value, Expr)})
    elif filename == str(SOURCES["relational"]).casefold() and line == 785:
        value = frame.f_locals["dif"]
        events.append({"kind": "relational", "case": case, "type": type_name(value),
                       "is_expr": isinstance(value, Expr)})
    return local_trace


def trace(frame, event, result):
    if event == "call" and any(
        frame.f_code.co_filename.casefold() == str(source).casefold() for source in SOURCES.values()
    ):
        return local_trace
    return None


tests = [
    str(TESTS[0]) + "::test_replacer",
    str(TESTS[1]) + "::test_FourierSeries__add__sub",
    str(TESTS[1]) + "::test_FourierSeries_finite",
    str(TESTS[2]) + "::test_arithmetic_sums",
    str(TESTS[3]) + "::test_simplify_relational",
]
case = "original_tests"
sys.settrace(trace)
try:
    pytest_result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert pytest_result == 0

x = symbols("x")
expr = x + 1
assert _sympify(expr) is expr
case = "minimal_fourier"
sys.settrace(trace)
try:
    minimal = runpy.run_path(str(HERE / "sympy_fourier_add_minimal.py"))
finally:
    sys.settrace(None)
assert isinstance(minimal["value"], FourierSeries)

limits = (x, -pi, pi)
bad_fourier = FiniteFourierSeries(Basic(), limits, sin(x))
general = fourier_series(x, limits)
case = "non_expr_fourier"
with warnings.catch_warnings(record=True) as captured:
    warnings.simplefilter("always")
    sys.settrace(trace)
    try:
        malformed = bad_fourier + general
    finally:
        sys.settrace(None)
    try:
        str(malformed)
    except AttributeError as error:
        fourier_failure = str(error)
    else:
        raise AssertionError("Expected malformed Fourier sum display to fail")

case = "non_expr_summand"
sys.settrace(trace)
try:
    try:
        Sum(Basic(), (x, 1, 3))
    except TypeError as error:
        summand_failure = str(error)
    else:
        raise AssertionError("Expected a non-expression summand to fail")
finally:
    sys.settrace(None)

assert any(e["kind"] == "matchpy" and e["case"] == "original_tests" and e["same_object"] for e in events)
assert any(e["kind"] == "limits" and e["case"] == "original_tests" and e["is_expr"] for e in events)
assert any(e["kind"] == "relational" and e["case"] == "original_tests" and e["is_expr"] for e in events)
assert any(e["kind"] == "fourier" and e["case"] == "minimal_fourier" and e["function_is_expr"] for e in events)
assert any(e["kind"] == "fourier" and e["case"] == "non_expr_fourier" and not e["function_is_expr"] for e in events)
output = {
    "python": sys.version,
    "executable": sys.executable,
    "matchpy_file": matchpy.__file__,
    "sources": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in [*SOURCES.values(), *TESTS]},
    "tests": tests,
    "pytest_exit_code": int(pytest_result),
    "events": events,
    "minimal_fourier_result_type": type_name(minimal["value"]),
    "fourier_non_expr_failure": fourier_failure,
    "fourier_non_expr_warnings": [type(w.message).__name__ for w in captured],
    "summand_non_expr_failure": summand_failure,
    "limits": [
        "Only selected original tests and constructed controls ran.",
        "MatchPy was loaded from the coordinator's separately installed session-local dependency directory.",
        "SymPy generated version metadata was supplied by an in-memory shim.",
        "Invalid Basic inputs violate documented expression contracts and do not establish normal use.",
    ],
}
(HERE / "sympy-four-cases-independent-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Original tests and independent controls passed; events:", len(events), flush=True)
