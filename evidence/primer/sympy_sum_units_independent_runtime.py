import json
import os
import sys
import traceback
import types
from pathlib import Path


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SUM_SOURCE = ROOT / r"sympy\concrete\summations.py"
UNIT_SOURCE = ROOT / r"sympy\physics\units\util.py"
SUM_TEST = ROOT / r"sympy\concrete\tests\test_sums_products.py"
UNIT_TEST = ROOT / r"sympy\physics\units\tests\test_util.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import Basic, Mul
from sympy.core.expr import Expr
from sympy.physics.units import convert_to, day, meter, second


sum_frames = set()
unit_frames = set()
sum_events = []
unit_events = []


def name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def trace(frame, event, result):
    source = frame.f_code.co_filename.casefold()
    if source == str(SUM_SOURCE).casefold() and frame.f_code.co_name == "_eval_sum_hyper":
        if event == "line" and frame.f_lineno == 1389:
            sum_frames.add(frame)
        if event == "return" and frame in sum_frames:
            sum_events.append({"result_type": name(result[0]), "result_is_expr": isinstance(result[0], Expr)})
            sum_frames.remove(frame)
    if source == str(UNIT_SOURCE).casefold() and frame.f_code.co_name == "convert_to":
        if event == "line" and frame.f_lineno == 136 and frame not in unit_frames:
            unit_frames.add(frame)
        if event == "return" and frame in unit_frames:
            unit_events.append({"result_type": name(result), "result_is_expr": isinstance(result, Expr)})
            unit_frames.remove(frame)
    return trace


tests = [
    str(SUM_TEST) + "::test_hypergeometric_sums",
    str(UNIT_TEST) + "::test_convert_to_quantities",
]
sys.settrace(trace)
try:
    pytest_result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert pytest_result == 0 and sum_events and unit_events
assert all(item["result_is_expr"] for item in sum_events + unit_events)
assert convert_to(day, second) == 86400 * second
try:
    convert_to(Basic(), 1)
except TypeError as error:
    failure = {
        "message": str(error),
        "trace": [{"file": item.filename, "line": item.lineno, "function": item.name}
                  for item in traceback.extract_tb(error.__traceback__)],
    }
else:
    raise AssertionError("Expected the accepted non-expression input to fail")
assert any(item["file"].casefold() == str(UNIT_SOURCE).casefold() and item["line"] == 136
           for item in failure["trace"])
assert convert_to(Basic(), meter) == Basic()
factor = Mul.fromiter(unit for unit in [second])
assert factor == second and not isinstance(factor, Mul)
try:
    factor.as_two_terms()
except AttributeError as error:
    singleton_error = str(error)
else:
    raise AssertionError("Expected the singleton factor to lack as_two_terms")
output = {
    "python": sys.version,
    "executable": sys.executable,
    "tests": tests,
    "pytest_exit_code": int(pytest_result),
    "sum_return_events": sum_events,
    "unit_return_events": unit_events,
    "documented_conversion": str(convert_to(day, second)),
    "basic_conversion_failure": failure,
    "basic_incompatible_unit_result": str(convert_to(Basic(), meter)),
    "singleton_factor_type": name(factor),
    "singleton_factor_error": singleton_error,
    "limits": [
        "Two original tests ran, not the entire SymPy suite; Python uses synthetic generated version metadata.",
        "Return tracing witnesses the original paths but does not establish all operand contracts.",
        "The Basic control is statically accepted but is not shown to be a documented supported expression.",
    ],
}
print("RUNTIME_JSON=" + json.dumps(output, ensure_ascii=False))
