from typing import reveal_type

from sympy import Add, Basic, Expr, Mul, Symbol
from sympy.core.add import _unevaluated_Add
from sympy.core.mul import _unevaluated_Mul


class NonExpr(Basic):
    is_commutative = True


def original_contract(expr: Expr, x: Symbol) -> None:
    negative = -expr
    reveal_type(negative)
    coefficient = expr.coeff(x, right=True)
    reveal_type(coefficient)
    independent = expr.as_independent(x)
    reveal_type(independent)
    extracted = expr.extract_multiplicatively(x)
    reveal_type(extracted)


def deprecated_constructor_controls(x: Symbol) -> None:
    bad_add = Add(x, NonExpr(), evaluate=False)
    bad_mul = Mul(x, NonExpr(), evaluate=False)
    reveal_type(bad_add.as_independent(NonExpr()))
    reveal_type(bad_mul.as_independent(NonExpr()))


def singleton_helper_controls(x: Symbol) -> None:
    direct_add = Add._from_args((x,))
    direct_mul = Mul._from_args((x,))
    unevaluated_add = _unevaluated_Add(x)
    unevaluated_mul = _unevaluated_Mul(x)
    reveal_type(direct_add)
    reveal_type(direct_mul)
    reveal_type(unevaluated_add)
    reveal_type(unevaluated_mul)
