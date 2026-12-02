from sympy import Symbol, fourier_series, pi, sin


x = Symbol("audit_x")
symbolic = fourier_series(x, (x, -pi, pi))
constant = fourier_series(1, (x, -pi, pi))
finite = fourier_series(sin(x), (x, -pi, pi))

reveal_type(symbolic)
reveal_type(constant)
reveal_type(finite)

symbolic.an.formula
symbolic.bn.formula
constant.an
constant.bn
finite.an.formula
finite.bn.formula
