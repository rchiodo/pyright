from __future__ import annotations

from collections.abc import Iterator
from typing import Any, reveal_type
from sympy import Expr
from sympy.tensor.array.expressions import ArrayDiagonal, ArraySymbol, ArrayTensorProduct
from sympy.vector import CoordSys3D
from sympy.vector.vector import BaseVector


KEY = CoordSys3D("Control")


class IterableExpr(Expr):
    def __iter__(self) -> Iterator[CoordSys3D]:
        yield KEY

    def separate(self, deep: bool = False, force: bool = False) -> Expr:
        return self


class IterableSubstitutingVector(BaseVector):
    def subs(self, arg1: object, arg2: object = None, **kwargs: Any) -> Expr:
        return IterableExpr()


def original_array_invalid_consumer() -> None:
    first = ArraySymbol("A", (2, 3))
    second = ArraySymbol("B", (3, 2))
    value = ArrayDiagonal(ArrayTensorProduct(first, second), (1, 2))
    explicit = value.as_explicit()  # pyright: ignore[reportAttributeAccessIssue]
    reveal_type(explicit)
    explicit.no_such_array_method()
