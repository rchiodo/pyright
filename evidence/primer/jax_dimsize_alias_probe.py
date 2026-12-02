from jax._src.export.shape_poly import DimSize as ShapeDimSize
from jax._src.export.shape_poly import _DimExpr
from jax._src.typing import DimSize as TypingDimSize


def shape_alias(value: ShapeDimSize) -> None:
    reveal_type(value)


def typing_alias(value: TypingDimSize) -> None:
    reveal_type(value)


reveal_type(_DimExpr.__sub__)
