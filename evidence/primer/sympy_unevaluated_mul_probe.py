from typing import reveal_type

from sympy import Symbol
from sympy.core.mul import _unevaluated_Mul


def use() -> None:
    symbol_result = _unevaluated_Mul(Symbol("x"))
    reveal_type(symbol_result)
    symbol_result.as_two_terms()
    symbol_result.definitely_missing_member()

    product_result = _unevaluated_Mul(Symbol("x"), Symbol("y"))
    reveal_type(product_result)
    product_result.as_two_terms()
