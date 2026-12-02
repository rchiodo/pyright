from __future__ import annotations

from typing import reveal_type

from sympy import Expr, Integer, Matrix, Symbol
from sympy.core.operations import AssocOp
from sympy.solvers.simplex import _abcd, _m
from sympy.vector.vector import BaseVector, VectorAdd, VectorMul


def original_false_path() -> None:
    parts = [[[1, 1], [-1, 1], [0, 1], [-1, 0]], [5, 1, 2, -1], [[1, 1]], [-1]]
    a, b, c, d = _abcd(_m(*parts), list=False)
    reveal_type(c)
    reveal_type(d)
    -c
    -d


def true_path() -> None:
    parts = _abcd(Matrix([[1, 2], [3, 4]]), list=True)
    reveal_type(parts)
    reveal_type(parts[0])


def unsupported_list_operation() -> None:
    -[Integer(1)]


def vector_contract(value: Expr) -> Expr:
    return value.separate()


def vector_override_control(value: VectorAdd, multiple: VectorMul) -> None:
    exp = Symbol("n")
    reveal_type(value._eval_power(exp))
    reveal_type(multiple._eval_power(exp))
    only_expression: Expr = value
    reveal_type(only_expression)


def abstract_assoc_is_not_expr(value: AssocOp) -> Expr:
    return value


def actual_vector(value: BaseVector) -> Expr:
    result = vector_contract(value)
    result.evalf()
    return result
