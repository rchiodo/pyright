from typing import Any

from sympy.core.expr import Expr
from sympy.core.operations import AssocOp


def invalid(lhs: AssocOp, rhs: Expr) -> object:
    return lhs - rhs


def valid(lhs: Expr, rhs: Expr) -> object:
    return lhs - rhs


def gradual(lhs: Any, rhs: Expr) -> object:
    return lhs - rhs
