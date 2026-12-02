from sympy import Function, Symbol, classify_ode
from sympy.core.expr import Expr
from sympy.core.function import AppliedUndef
from sympy.solvers.ode.single import SecondLinearBessel, SingleODEProblem


class ZeroSymbol(Symbol):
    def __bool__(self) -> bool:
        return False


def bessel_equation(coefficient: Expr) -> tuple[Expr, AppliedUndef, Symbol]:
    x = Symbol("x")
    f = Function("f")(x)
    assert isinstance(f, AppliedUndef)
    equation = x**2 * f.diff(x, 2) + x * f.diff(x) + (x**2 - coefficient) * f
    return equation, f, x


def match_bessel(coefficient: Expr) -> bool:
    equation, f, x = bessel_equation(coefficient)
    return SecondLinearBessel(SingleODEProblem(equation, f, x)).matches()


def classify_bessel(coefficient: Expr) -> None:
    equation, f, _ = bessel_equation(coefficient)
    classify_ode(equation, f)


if __name__ == "__main__":
    classify_bessel(ZeroSymbol("z", zero=True))
