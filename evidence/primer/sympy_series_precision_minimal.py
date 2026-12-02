from typing import TYPE_CHECKING, assert_type

from sympy.core.expr import Expr
from sympy.core.function import Derivative, Function, Subs
from sympy.core.symbol import Symbol


class TestF(Function):
    pass


x = Symbol("x")
value = x * Subs(Derivative(TestF(x), x), x, 0)

if TYPE_CHECKING:
    assert_type(value, Expr)
    reveal_type(value.free_symbols)
    value.free_symbols.missing_probe_method()
