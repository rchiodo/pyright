from sympy import ConditionSet, S, symbols

x, y = symbols("x y")
result = ConditionSet(y, y > 0, ConditionSet(x, y < x, S.Reals))
