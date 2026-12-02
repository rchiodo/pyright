from sympy.polys.domains import ZZ
from sympy.polys.polyclasses import DMP


coefficients = ZZ.map([1, 0, 20, 0, 150, 0, 500, 0, 625, -2, 0, -10, 9])
DMP(coefficients, ZZ)
