from sympy import Symbol, fourier_series, pi, sin
from sympy.series.fourier import FiniteFourierSeries


def consume_finite(value: FiniteFourierSeries) -> None:
    reveal_type(value.an)
    reveal_type(value.bn)
    value.an.formula
    value.bn.formula


x = Symbol("audit_x")
series = fourier_series(sin(x), (x, -pi, pi))
if isinstance(series, FiniteFourierSeries):
    reveal_type(series)
    series.an.formula
    series.bn.formula
