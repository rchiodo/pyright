from sympy.assumptions.ask import _normalize_expr
from sympy.assumptions.lra_satask import lra_satask
from sympy.assumptions.satask import satask
from sympy.logic.boolalg import And


def check(proposition, assumptions=True):
    assumptions = And(assumptions)
    assumptions = _normalize_expr(assumptions)
    first = satask(proposition, assumptions=assumptions)
    second = lra_satask(proposition, assumptions=assumptions)
    return first, second
