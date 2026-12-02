# pyright: strict

from typing import reveal_type

from sympy import Basic, Function, Subs, symbols


def consume(value: Basic) -> str:
    return str(value)


x, y = symbols("x y")
f = Function("f")
substitution = Subs(f(x, y), (x, y), (0, 1))
variables = substitution.variables
reveal_type(variables)
consume(substitution.variables)

empty_substitution = Subs(x, (), ())
reveal_type(empty_substitution)
empty_substitution.variables
