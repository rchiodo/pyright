from __future__ import annotations

from sympy.core.expr import Expr
from sympy.core.symbol import Symbol
from sympy.external.gmpy import MPQ, MPZ
from sympy.polys.densebasic import dup
from sympy.polys.domains import ZZ
from sympy.polys.domains.domain import Domain
from sympy.polys.domains.realfield import RealField
from sympy.polys.rootconditions import _dup_routh_hurwitz_fraction_free, dup_routh_hurwitz


class StrictRealField(RealField):
    alias = "RealField"

    def is_one(self, a: object) -> bool:
        if not isinstance(a, self.tp):
            raise TypeError(f"not a real-field element: {type(a).__name__}")
        return super().is_one(a)


def valid_strict_real() -> object:
    field = StrictRealField()
    coefficients = [field.dtype(value) for value in (1, 6, 11, 6)]
    return dup_routh_hurwitz(coefficients, field)


def valid_domain(coefficients: dup[MPZ], domain: Domain[MPZ]) -> None:
    _dup_routh_hurwitz_fraction_free(coefficients, domain, ZZ.is_negative)


def incompatible_domain(coefficients: dup[MPZ], domain: Domain[MPQ]) -> None:
    _dup_routh_hurwitz_fraction_free(coefficients, domain, ZZ.is_negative)


def valid_substitution(expression: Expr, root: Expr) -> None:
    expression.subs(Symbol("x"), root)


def tuple_substitution(expression: Expr, root: tuple[Expr, int]) -> None:
    expression.subs(Symbol("x"), root)
