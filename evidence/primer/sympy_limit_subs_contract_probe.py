from sympy import Expr, Symbol

from sympy_limit_basic_substitution_probe import MissingFallback, MissingLeadTerm


def leadterm_declared_substitution() -> Expr:
    x = Symbol("x")
    return MissingLeadTerm(x).subs(x, x + 1)


def fallback_declared_substitution() -> Expr:
    x = Symbol("x")
    return MissingFallback(x).subs(x, x + 1)
