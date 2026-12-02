from sympy import Basic, Expr, Symbol, limit, sin


class LeadTermOnly(Basic):
    def leadterm(self, *args: object, **kwargs: object) -> tuple[Basic, Basic]:
        raise ValueError("use the leading-term fallback")


class MissingLeadTerm(Expr):
    def _eval_is_meromorphic(self, x, a) -> bool:
        return False

    def _eval_subs(self, old: Basic, new: Basic) -> Basic | None:
        return Basic()


class MissingFallback(Expr):
    def _eval_is_meromorphic(self, x, a) -> bool:
        return False

    def _eval_subs(self, old: Basic, new: Basic) -> Basic | None:
        return LeadTermOnly()


def original_leadterm_failure():
    x = Symbol("x")
    return limit(MissingLeadTerm(x), x, 1)


def original_fallback_failure():
    x = Symbol("x")
    return limit(MissingFallback(x), x, 1)


def ordinary_control():
    x = Symbol("x")
    return limit(sin(x) / x, x, 0)
