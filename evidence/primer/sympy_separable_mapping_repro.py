from sympy import Function, Symbol
from sympy.core.function import AppliedUndef
from sympy.solvers.ode.single import Separable, SingleODEProblem


def consume(solver: Separable) -> None:
    m1 = solver._get_match_object()[0]
    if isinstance(m1, dict):
        for value in m1.values():
            value.append(1)


x = Symbol("x")
f = Function("f")(x)
assert isinstance(f, AppliedUndef)
solver = Separable(SingleODEProblem(f.diff(x) - f, f, x))
assert solver.matches()
consume(solver)
