# Reduced from sympy/simplify/simplify.py (separatevars / _separatevars / _separatevars_dict).
# Commit cd578624f (#11612) makes the binder add the base of an index-assignment
# target ("args" in "args[i] = ...") to the enclosing loop's set of affected
# code-flow expressions. Reading "args" after the loop now goes through the loop
# label. In this recursive, unannotated helper the inferred return type of
# _separatevars then collapses from "Mul | Expr" to "Unknown", so downstream
# checks on its result are lost.


class Expr:
    args: tuple = ()
    is_Add = False
    is_Mul = False
    is_number = False
    free_symbols: set = set()

    def func(self, *a) -> "Expr": ...
    def __mul__(self, o) -> "Expr": ...


class Abs(Expr):
    pass


class Add(Expr):
    def __init__(self, *a): ...


class Mul(Expr):
    def __init__(self, *a): ...


def posify(e):
    return e, {}


commonc = Expr()
arg = Expr()
c: list = []
nc: list = []


def separatevars(expr, symbols=[], dict=False, force=False):
    if dict:
        return _separatevars_dict(_separatevars(expr, force), symbols)
    else:
        return _separatevars(expr, force)


def _separatevars(expr, force):
    if isinstance(expr, Abs):
        if arg.is_Mul and (not arg.is_number):
            s = separatevars(arg, dict=True, force=force)
            if s is not None:
                return Mul(*map(expr.func, s.values()))
    _expr = expr
    args = list(expr.args)
    for i, a in enumerate(args):
        args[i] = Mul(*c) * Mul(*nc)  # index assignment inside the loop is required
    nonsepar = Add(*args)
    if len(nonsepar.free_symbols) > 1:
        _expr, reps = posify(_expr) if force else (_expr, {})
        if not _expr.is_Add:
            pass
    return commonc * nonsepar


def _separatevars_dict(expr, symbols):
    if symbols:
        pass
    elif symbols is None:
        return {"coeff": expr}


def use(e: Expr):
    r = _separatevars(e, False)
    reveal_type(r)
    r.no_such_member  # reported on 1.1.414; silently accepted on main
