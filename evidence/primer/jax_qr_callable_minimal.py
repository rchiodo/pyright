from typing import Any, Literal, Protocol, assert_type

import jax.numpy as jnp
from jax._src.scipy.linalg import qr
from jax._src.typing import Array, ArrayLike


class FullPivotQR(Protocol):
    def __call__(
        self, a: ArrayLike, overwrite_a: bool = False, lwork: Any = None, *,
        mode: Literal["full", "economic"], pivoting: Literal[True] = True, check_finite: bool = True,
    ) -> tuple[Array, Array, Array]: ...


def consume(factory: FullPivotQR, a: ArrayLike) -> Array:
    result = factory(a, mode="full")
    assert_type(result, tuple[Array, Array, Array])
    return result[2]


if __name__ == "__main__":
    consume(qr, jnp.eye(2))
