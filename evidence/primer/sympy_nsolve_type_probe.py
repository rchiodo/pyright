from typing import reveal_type

from sympy import Symbol
from sympy.solvers import nsolve


def solver_return_types() -> None:
    x = Symbol("x")
    default_result = nsolve(x - 1, x, 0)
    reveal_type(default_result)
    dictionary_result = nsolve(x - 1, x, 0, dict=True)
    reveal_type(dictionary_result)
    if isinstance(dictionary_result, list):
        solution = dictionary_result[0]
        reveal_type(solution)
        for key, value in solution.items():
            reveal_type(key)
            reveal_type(value)
            key.decode()
            value.decode()
