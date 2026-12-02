from __future__ import annotations

from typing import Any, reveal_type
from sympy import Basic, Expr, Symbol
from sympy.tensor.array.expressions import ArrayDiagonal, ArraySymbol, ArrayTensorProduct
from sympy.vector import CoordSys3D
from sympy.vector.vector import BaseVector, Vector


def vector_before_and_after_substitution(value: Vector) -> None:
    reveal_type(value)
    reveal_type(value.separate())
    substituted = value.subs({})
    reveal_type(substituted)
    reveal_type(substituted.separate())


class ScalarSubstitutingVector(BaseVector):
    def subs(self, arg1: object, arg2: object = None, **kwargs: Any) -> Expr:
        return Symbol("substituted")


def original_array_shape() -> None:
    first = ArraySymbol("A", (2, 3))
    second = ArraySymbol("B", (3, 2))
    value = ArrayDiagonal(ArrayTensorProduct(first, second), (1, 2))
    reveal_type(value)
    explicit = value.as_explicit()
    reveal_type(explicit)
    explicit[0, 0, 0]


def empty_diagonal_returns_input(value: Expr) -> None:
    result = ArrayDiagonal(value)
    reveal_type(result)
    result.as_explicit()


def generic_basic_has_no_array_protocol(value: Basic) -> None:
    value.as_explicit()
    value[0]
