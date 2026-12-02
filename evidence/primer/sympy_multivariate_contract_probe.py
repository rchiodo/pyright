from typing import reveal_type

from sympy import Basic, Matrix
from sympy.stats.symbolic_multivariate_probability import ExpectationMatrix
from sympy.stats.tests.test_symbolic_multivariate import A2, B2, X2, m1


def random_matrix() -> None:
    value = m1 * B2 * X2
    reveal_type(value)
    result = ExpectationMatrix(value)
    reveal_type(result)
    result.shape
    A2 * result
    expected: ExpectationMatrix = result


def nonrandom_matrix() -> None:
    value = Matrix([[1], [2]])
    reveal_type(value)
    result = ExpectationMatrix(value)
    reveal_type(result)
    result.shape
    A2 * result
    expected: ExpectationMatrix = result


def plain_basic() -> None:
    result = ExpectationMatrix(Basic())
    reveal_type(result)
    result.shape
    expected: ExpectationMatrix = result
