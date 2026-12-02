from typing import reveal_type

from sympy import Wild, factor
from sympy.core.expr import Expr


def guarded_match(coefficient: Expr, d: Wild) -> None:
    if coefficient == 0:
        return
    result = factor(coefficient).match(d**2)
    reveal_type(result)
    reveal_type(result[d])
