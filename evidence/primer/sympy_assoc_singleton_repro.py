from sympy import Add, Expr, Mul, Symbol


def needs_add(value: Add) -> None:
    value.flatten([])


def needs_mul(value: Mul) -> None:
    value.flatten([])


def single_add(value: Expr) -> None:
    needs_add(Add._from_args((value,)))


def single_mul(value: Expr) -> None:
    needs_mul(Mul._from_args((value,)))


def witnesses() -> None:
    single_add(Symbol("x"))
    single_mul(Symbol("x"))


def valid_controls() -> None:
    x, y = Symbol("x"), Symbol("y")
    add = Add(x, y, evaluate=False)
    mul = Mul(x, y, evaluate=False)
    assert isinstance(add, Add)
    assert isinstance(mul, Mul)
    needs_add(add)
    needs_mul(mul)
