from sympy import pi, sin, symbols
from sympy.series.fourier import fourier_series

x = symbols("x")
limits = (x, -pi, pi)
finite = fourier_series(sin(x), limits)
general = fourier_series(x, limits)
value = finite + general
