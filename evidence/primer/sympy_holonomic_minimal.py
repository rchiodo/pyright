from sympy import S, Symbol, hyper
from sympy.holonomic.holonomic import from_hyper
from sympy.simplify.hyperexpand import hyperexpand


x = Symbol("x")
p = from_hyper(hyper((-2, -3), (S.Half,), x))
s = hyperexpand(hyper((-2, -3), (S.Half,), x))
C_0 = Symbol("C_0")
D_0 = Symbol("D_0")
assert (p.to_expr().subs({C_0: 1, D_0: 0}) - s).simplify() == 0
