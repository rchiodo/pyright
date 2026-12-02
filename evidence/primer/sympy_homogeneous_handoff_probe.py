from typing import reveal_type

from sympy import Eq, Symbol, log
from sympy.simplify.simplify import logcombine
from sympy.solvers.ode.single import (
    HomogeneousCoeffSubsDepDivIndep,
    HomogeneousCoeffSubsIndepDivDep,
)


def solver_results(
    dep: HomogeneousCoeffSubsDepDivIndep, indep: HomogeneousCoeffSubsIndepDivDep
) -> None:
    dep_solution = dep._get_general_solution()
    indep_solution = indep._get_general_solution()
    reveal_type(dep_solution)
    reveal_type(dep_solution[0])
    reveal_type(indep_solution)
    reveal_type(indep_solution[0])
    dep_solution[0].lhs
    indep_solution[0].lhs


def boolean_control(p: Symbol, q: Symbol) -> None:
    relation = Eq(log(p * q), log(p) + log(q), evaluate=False)
    combined = logcombine(relation, force=True)
    reveal_type(combined)
    combined.lhs
