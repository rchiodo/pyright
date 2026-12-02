from sympy import Basic, Expr, Product, symbols


def operator_controls(expr: Expr, basic: Basic, items: tuple[object, ...]) -> None:
    _ = expr * expr
    _ = expr * basic
    _ = expr * items
    _ = basic * items
    _ = items * items


class CustomProduct(Product):
    pass


def receiver_controls(p: Product, custom: CustomProduct) -> None:
    reveal_type(p.doit())
    reveal_type(custom.doit())


i, n = symbols("i n", integer=True)
reveal_type(Product(i, (i, 1, n)).doit())
