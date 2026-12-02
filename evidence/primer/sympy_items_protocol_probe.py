from sympy.core.basic import Basic, _SupportsItems
from sympy.matrices.dense import MutableDenseMatrix
from sympy.matrices.expressions.matexpr import MatrixSymbol


def accept_wide(value: _SupportsItems[Basic | complex, Basic | complex]) -> None:
    reveal_type(value.items)


def accept_narrow(value: _SupportsItems[MatrixSymbol, Basic | complex]) -> None:
    pass


def check(
    bad: dict[MatrixSymbol, MutableDenseMatrix],
    valid: dict[Basic, Basic],
) -> None:
    accept_wide(bad)
    accept_wide(valid)
    accept_narrow(valid)
