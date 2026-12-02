from sympy.core.basic import Basic
from sympy.core.containers import Tuple
from sympy.core.expr import Expr
from sympy.matrices.matrixbase import MatrixBase
from sympy.physics.vector.dyadic import Dyadic
from sympy.physics.vector.vector import Vector
from sympy.tensor.indexed import Indexed, IndexedBase


def operands(indexed: Indexed, other: Indexed, value: Tuple) -> None:
    _ = indexed - other
    _ = value - value
    _ = value - indexed
    _ = indexed - value


def receivers(dyadic: Dyadic, matrix: MatrixBase, vector: Vector) -> None:
    dyadic.dot(vector)
    matrix.dot(vector)


def annotation_control(value: tuple[Tuple, ...]) -> None:
    indices: tuple[tuple[int, ...], ...] = value


def products(expr: Expr, basic: Basic, lhs: Indexed, rhs: Indexed, base: IndexedBase) -> None:
    _ = expr * basic
    _ = lhs * rhs * base
