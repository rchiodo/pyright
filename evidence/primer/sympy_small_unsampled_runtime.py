import json
import os
import sys
import types
from pathlib import Path


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
DECORATOR_TEST = ROOT / r"sympy\utilities\tests\test_decorator.py"
SERIES_TEST = ROOT / r"sympy\series\tests\test_series.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import Derivative, Expr, Subs


observed_wrappers = []
series_operands = []


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def trace(frame, event, arg):
    if event != "line":
        return trace
    filename = frame.f_code.co_filename.casefold()
    if filename == str(DECORATOR_TEST).casefold() and frame.f_lineno == 57:
        observed_wrappers.append((frame.f_locals["new_my_func"], frame.f_globals["x"]))
    if filename == str(SERIES_TEST).casefold() and frame.f_lineno == 160 and not series_operands:
        function = frame.f_locals["TestF"]
        x = frame.f_globals["x"]
        lhs = function(0)
        rhs = x * Subs(Derivative(function(x), x), x, 0)
        series_operands.append(
            {
                "lhs_type": type_name(lhs),
                "lhs_is_expr": isinstance(lhs, Expr),
                "rhs_type": type_name(rhs),
                "rhs_is_expr": isinstance(rhs, Expr),
                "rhs": str(rhs),
                "sum_type": type_name(lhs + rhs),
            }
        )
    return trace


test_ids = [str(DECORATOR_TEST) + "::test_wraps", str(SERIES_TEST) + "::test_issue_3978"]
sys.settrace(trace)
try:
    result = pytest.main(["-q", "-p", "no:cacheprovider", *test_ids])
finally:
    sys.settrace(None)
assert result == 0
assert len(observed_wrappers) == 1 and len(series_operands) == 1, (
    len(observed_wrappers), len(series_operands)
)
wrapper, x = observed_wrappers[0]
assert wrapper.is_my_func is True
assert wrapper(x) is None
assert wrapper([x, 1]) == [None, None]
assert series_operands[0]["lhs_is_expr"] and series_operands[0]["rhs_is_expr"]
output = {
    "python": sys.version,
    "executable": sys.executable,
    "pytest_arguments": test_ids,
    "pytest_exit_code": int(result),
    "decorator_original_wrapper_single_return": repr(wrapper(x)),
    "decorator_original_wrapper_iterable_return": repr(wrapper([x, 1])),
    "decorator_original_attribute": wrapper.is_my_func,
    "series_original_operands": series_operands,
    "limits": [
        "Two original test functions ran in the primer environment with synthetic generated version metadata.",
        "The series operands were additionally evaluated in a trace callback, not replaced in the test.",
    ],
}
print("RUNTIME_JSON=" + json.dumps(output, ensure_ascii=False))
