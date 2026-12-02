from typing import reveal_type

from sympy import symbols
from sympy.core.singleton import S
from sympy.series.sequences import SeqBase, SeqFormula, SeqPer


reveal_type(S.EmptySequence)


def periodic(left: SeqPer, right: SeqPer) -> None:
    reveal_type(left._add(right))
    reveal_type(left._mul(right))
    reveal_type(left.coeff_mul(2))


def formula(left: SeqFormula, right: SeqFormula) -> None:
    result = left._add(right)
    reveal_type(result)
    if result is not None:
        reveal_type(result)
        result.formula
        result.definitely_missing_member()
    reveal_type(left._mul(right))
    reveal_type(left.coeff_mul(2))


def use_base(seq: SeqBase) -> None:
    iterator = seq.__iter__()
    reveal_type(iterator)
    iterator.send(None)


n = symbols("n")
empty_formula = SeqFormula(n, (n, 5, 0))
reveal_type(empty_formula)
empty_formula.formula
