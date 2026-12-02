from typing import reveal_type

from sympy import Basic, Expr, ImmutableDenseNDimArray, Indexed, IndexedBase, Symbol, Tuple


def original_operand_shapes(
    christoffel: ImmutableDenseNDimArray, riemann: ImmutableDenseNDimArray, scalar: Expr
) -> None:
    value = christoffel[0, 1, 1]
    product = scalar * value
    pair_product = christoffel[0, 1, 1] * christoffel[1, 0, 1]
    difference = pair_product - christoffel[1, 1, 0] * christoffel[0, 1, 0]
    tensor_value = riemann[0, 1, 0, 1]
    reveal_type(value)
    reveal_type(product)
    reveal_type(pair_product)
    reveal_type(difference)
    reveal_type(tensor_value)


def declared_arithmetic(indexed: Indexed, basic: Basic, expr: Expr, pair: Tuple) -> None:
    indexed * basic
    basic * indexed
    pair - expr
    expr - pair


def constructor_examples() -> None:
    indexed = IndexedBase("primer_A")[Symbol("primer_i")]
    array = ImmutableDenseNDimArray([indexed, Basic()])
    reveal_type(array[0])
    reveal_type(array[Symbol("primer_i")])
