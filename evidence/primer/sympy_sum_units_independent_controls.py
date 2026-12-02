from typing import TYPE_CHECKING

from sympy import Basic, Mul
from sympy.core.expr import Expr
from sympy.physics.units import convert_to, day, second


def invalid_product(lhs: Expr, rhs: Basic) -> object:
    return lhs * rhs


def valid_product(lhs: Expr, rhs: Expr) -> object:
    return lhs * rhs


if TYPE_CHECKING:
    factor = Mul.fromiter(unit for unit in [second])
    reveal_type(factor)
    factor.as_two_terms()
    convert_to(Basic(), 1)
    convert_to(day, second)
