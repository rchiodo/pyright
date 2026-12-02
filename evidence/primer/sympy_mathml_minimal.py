from sympy.core.symbol import symbols
from sympy.tensor.indexed import IndexedBase

a, b, c, d, e = symbols("a b c d e")
value = IndexedBase(a)[b] * IndexedBase(c)[d] * IndexedBase(e)
