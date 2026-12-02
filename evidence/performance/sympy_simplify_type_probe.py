from typing import reveal_type

from sympy import Basic, Expr, Mul, Number, Rational, S, Symbol, log
from sympy.core.mul import _unevaluated_Mul
from sympy.core.rules import Transform
from sympy.simplify.simplify import logcombine


def mapping_control(expr: Basic, rule: Transform) -> None:
    reveal_type(rule)
    expr.xreplace(rule)


def coefficient_control(expr: Mul) -> None:
    unevaluated = _unevaluated_Mul(*expr.args)
    reveal_type(unevaluated)
    coefficient, rest = unevaluated.as_coeff_Mul()
    reveal_type(coefficient)
    if coefficient.is_Rational:
        reveal_type(coefficient)
        coefficient.q
    unevaluated.definitely_missing_member()


def log_argument_control(expr: Expr) -> None:
    result = logcombine(expr)
    reveal_type(result)
    log(result, evaluate=False)


def rational_control(value: Rational) -> None:
    value.q


class NonExpr(Basic):
    is_commutative = True


class BadRational(Number):
    is_Rational = True

    def __new__(cls):
        return Expr.__new__(cls)


def custom_controls() -> None:
    non_expr_product = Mul(S.One, NonExpr(), evaluate=False)
    reveal_type(non_expr_product)
    logcombine(non_expr_product)
    bad_rational_product = Mul(BadRational(), log(2), evaluate=False)
    reveal_type(bad_rational_product)
    logcombine(bad_rational_product)


def valid_symbol_return() -> None:
    value = _unevaluated_Mul(Symbol("x"))
    reveal_type(value)
    value.as_two_terms()
