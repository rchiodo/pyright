import importlib
import json
import sys
import types
from pathlib import Path


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\solvers\solvers.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

from sympy import Basic, Integer, LambertW, Rational, exp, log, solve, sqrt, symbols
from sympy.core.expr import Expr
from sympy.core.operations import AssocOp, LatticeOp


class Join(LatticeOp):
    zero = Integer(0)
    identity = Integer(1)


solvers = importlib.import_module("sympy.solvers.solvers")
x = symbols("positive_x", positive=True)
assert issubclass(Integer, Basic)
assert solvers.solve_linear(x, 3) == (x, Integer(3))
try:
    solvers.solve_linear(Basic(), 3)
except TypeError as error:
    basic_error = str(error)
else:
    raise AssertionError("Expected Basic subtraction to fail")

nonexpr = Join(Integer(2), Integer(3))
assert isinstance(nonexpr, AssocOp) and not isinstance(nonexpr, Expr)
assert nonexpr.is_Add is False
try:
    nonexpr - Integer(1)
except TypeError as error:
    assocop_error = str(error)
else:
    raise AssertionError("Expected non-expression AssocOp subtraction to fail")

events = []


def trace(frame, event, arg):
    if (
        event == "line"
        and frame.f_code.co_filename.casefold() == str(SOURCE).casefold()
        and frame.f_code.co_name == "_tsolve"
        and frame.f_lineno == 2742
    ):
        lhs, rhs, original = frame.f_locals["f"], frame.f_locals["rhs"], frame.f_locals["lhs"]
        events.append(
            {
                "f_type": f"{type(lhs).__module__}.{type(lhs).__qualname__}",
                "rhs_type": f"{type(rhs).__module__}.{type(rhs).__qualname__}",
                "original_lhs_type": f"{type(original).__module__}.{type(original).__qualname__}",
                "f": str(lhs),
                "rhs": str(rhs),
                "lhs_is_add": original.is_Add,
                "is_expr": isinstance(lhs, Expr),
                "subtraction_type": f"{type(lhs - rhs).__module__}.{type(lhs - rhs).__qualname__}",
            }
        )
    return trace


sys.settrace(trace)
try:
    result = solve(x + log(x) + log(2 * x) - 3, x)
finally:
    sys.settrace(None)
assert result == [2 * LambertW(sqrt(2) * exp(Rational(3, 2)) / 4)]
assert events and all(event["is_expr"] and event["lhs_is_add"] for event in events)

print(
    json.dumps(
        {
            "python": sys.version,
            "executable": sys.executable,
            "integer_is_basic": True,
            "solve_linear_symbol_integer": [str(x), "3"],
            "solve_linear_basic_error": basic_error,
            "nonexpr_assocop_error": assocop_error,
            "nonexpr_assocop_is_add": nonexpr.is_Add,
            "solve_result": [str(value) for value in result],
            "target_events": events,
            "limits": [
                "The version module is synthetic because this checkout lacks generated version metadata.",
                "The non-expression AssocOp is not shown reaching the solver site.",
                "The witnessed solver call does not establish logcombine's complete return contract.",
            ],
        },
        ensure_ascii=False,
    )
)
