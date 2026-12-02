from sympy import Interval, Symbol
from sympy.stats import ContinuousRV
from sympy.stats.crv import SingleContinuousDistribution


def bounds(dist: SingleContinuousDistribution):
    return float(dist.set._inf), float(dist.set._sup)


z = Symbol("z", real=True)
lo = Symbol("lo", real=True)
numeric = ContinuousRV(z, 1, set=Interval(1, 2)).pspace.distribution
symbolic = ContinuousRV(z, 1, set=Interval(lo, lo + 1)).pspace.distribution
assert bounds(numeric) == (1.0, 2.0)
try:
    bounds(symbolic)
except TypeError as error:
    assert str(error) == "Cannot convert expression to float"
else:
    raise AssertionError("symbolic bound unexpectedly converted")
