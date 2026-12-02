from typing import reveal_type

from sympy import Expr, Mul, Symbol, log
from sympy.core.relational import Equality
from sympy.simplify.radsimp import collect_const
from sympy.simplify.simplify import logcombine


def collect_control(expr: Expr) -> None:
    collected = collect_const(expr)
    reveal_type(collected)
    Mul.make_args(collected)
    collected.definitely_missing_member()


def equality_control(equation: Equality) -> None:
    result = logcombine(equation, force=True)
    reveal_type(result)
    if isinstance(result.lhs, log) and result.rhs == 0:
        result.lhs
    equations = [equation]
    equations[0] = result


def expression_control() -> None:
    x = Symbol("x")
    collected = collect_const(x)
    reveal_type(collected)
    Mul.make_args(collected)
