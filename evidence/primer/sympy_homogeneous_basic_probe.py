from sympy import Basic, Dummy, Expr, Symbol, homogeneous_order
from sympy.solvers.bivariate import _linab


class BasicDuringSubs(Expr):
    def _eval_subs(self, old: Basic, new: Basic) -> Basic | None:
        for symbol in new.free_symbols:
            if isinstance(symbol, Dummy):
                return Basic(symbol)
        return None


class BasicDuringExpand(Expr):
    def _eval_expand_basic(self, **hints: object) -> Basic:
        if hints.get("mul") is False:
            return Basic()
        return self


def original_site_failure():
    x = Symbol("x")
    return homogeneous_order(BasicDuringSubs(x), x)


def ordinary_control():
    x = Symbol("x")
    return homogeneous_order(x**2, x)


def declared_expr_substitution() -> Expr:
    x = Symbol("x")
    t = Dummy("t")
    return BasicDuringSubs(x).subs(x, t * x)


def bivariate_site_failure():
    x = Symbol("x")
    y = Symbol("y")
    return _linab(1 + BasicDuringExpand(x, y), x)


def bivariate_ordinary_control():
    x = Symbol("x")
    return _linab(2 * x + 3, x)


def declared_expr_expansion() -> Expr:
    x = Symbol("x")
    y = Symbol("y")
    return BasicDuringExpand(x, y).expand(mul=False, multinomial=False)


def invalid_member_control():
    return Basic().as_independent(Symbol("x"))
