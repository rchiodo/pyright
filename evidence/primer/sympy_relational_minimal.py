from sympy.core.basic import Basic
from sympy.core.relational import is_eq
from sympy.core.sympify import _sympify
from sympy.logic.boolalg import Boolean


def compare(lhs: Basic, rhs: Basic) -> Boolean:
    value = is_eq(lhs, rhs)
    if value is not None:
        return _sympify(value)
    raise ValueError("equality is indeterminate")
