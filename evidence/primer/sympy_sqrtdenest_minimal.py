from sympy import sqrt, sqrtdenest


w = 1 + sqrt(2) + sqrt(3) + sqrt(5) + sqrt(7)
assert sqrtdenest(sqrt((w**2).expand())) == w
