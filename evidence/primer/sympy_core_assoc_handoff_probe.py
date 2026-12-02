from typing import reveal_type

from sympy import Add, Basic, Expr, Mul, Pow


def needs_add(value: Add) -> None:
    value.flatten([])


def needs_mul(value: Mul) -> None:
    value.flatten([])


def original_shapes(left: Expr, right: Expr, exponent: Expr, additive: Add, product: Mul) -> None:
    sum_result = Add._from_args((left, right))
    product_result = Mul._from_args((left, right))
    reveal_type(sum_result)
    reveal_type(product_result)
    sum_result + left
    result: Expr = product_result
    Pow(product_result, exponent, evaluate=False)
    reveal_type(additive._eval_power(exponent))
    reveal_type(product._eval_power(exponent))
    reveal_type(result)


def singleton_controls(value: Expr, invalid: Basic) -> None:
    single_sum = Add._from_args((value,))
    single_product = Mul._from_args((value,))
    invalid_sum = Add._from_args((invalid,))
    invalid_product = Mul._from_args((invalid,))
    reveal_type(single_sum)
    reveal_type(single_product)
    reveal_type(invalid_sum)
    reveal_type(invalid_product)
    needs_add(single_sum)
    needs_mul(single_product)
