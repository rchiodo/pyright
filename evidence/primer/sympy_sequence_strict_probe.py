# pyright: strict

from typing import reveal_type

from sympy.series.sequences import SeqFormula, SeqPer


def scale_periodic(seq: SeqPer) -> SeqPer:
    result = seq.coeff_mul(2)
    reveal_type(result)
    return result


def scale_formula(seq: SeqFormula) -> SeqFormula:
    result = seq.coeff_mul(2)
    reveal_type(result)
    return result


def add_periodic(left: SeqPer, right: SeqPer) -> SeqPer | None:
    result = left._add(right)
    reveal_type(result)
    return result


def multiply_periodic(left: SeqPer, right: SeqPer) -> SeqPer | None:
    result = left._mul(right)
    reveal_type(result)
    return result


def add_formula(left: SeqFormula, right: SeqFormula) -> SeqFormula | None:
    result = left._add(right)
    reveal_type(result)
    return result


def multiply_formula(left: SeqFormula, right: SeqFormula) -> SeqFormula | None:
    result = left._mul(right)
    reveal_type(result)
    return result
