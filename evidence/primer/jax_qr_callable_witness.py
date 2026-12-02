from collections.abc import Callable
from typing import Any, Literal, Protocol, assert_type

from jax._src.scipy.linalg import qr, qr_multiply
from jax._src.typing import Array, ArrayLike

from jax_qr_overlap_controls import safe


class FullPivotQR(Protocol):
    def __call__(
        self, a: ArrayLike, overwrite_a: bool = False, lwork: Any = None, *,
        mode: Literal["full", "economic"], pivoting: Literal[True] = True, check_finite: bool = True,
    ) -> tuple[Array, Array, Array]: ...


class RPivotQR(Protocol):
    def __call__(
        self, a: ArrayLike, overwrite_a: bool = False, lwork: Any = None, *,
        mode: Literal["r"], pivoting: Literal[True] = True, check_finite: bool = True,
    ) -> tuple[Array, Array]: ...


def full_consumer(factory: FullPivotQR, a: ArrayLike) -> Array:
    result = factory(a, mode="full")
    assert_type(result, tuple[Array, Array, Array])
    return result[2]


def full_explicit(factory: FullPivotQR, a: ArrayLike) -> Array:
    return factory(a, mode="full", pivoting=True)[2]


def r_consumer(factory: RPivotQR, a: ArrayLike) -> Array:
    result = factory(a, mode="r")
    assert_type(result, tuple[Array, Array])
    return result[1]


def r_explicit(factory: RPivotQR, a: ArrayLike) -> Array:
    return factory(a, mode="r", pivoting=True)[1]


def multiply_consumer(factory: Callable[[ArrayLike, ArrayLike], tuple[Array, Array, Array]],
                      a: ArrayLike, c: ArrayLike) -> Array:
    result = factory(a, c)
    assert_type(result, tuple[Array, Array, Array])
    return result[2]


def multiply_nonpivot_consumer(factory: Callable[[ArrayLike, ArrayLike], tuple[Array, Array]],
                               a: ArrayLike, c: ArrayLike) -> Array:
    return factory(a, c)[1]


def scalar_consumer(factory: Callable[[object], str]) -> str:
    return factory(object()).upper()


def prove_acceptance(a: ArrayLike, c: ArrayLike) -> None:
    full_consumer(qr, a)
    full_explicit(qr, a)
    r_consumer(qr, a)
    r_explicit(qr, a)
    multiply_consumer(qr_multiply, a, c)
    multiply_nonpivot_consumer(qr_multiply, a, c)
    scalar_consumer(safe)


def wrong_arguments(factory: Callable[[str, str], tuple[Array, Array, Array]]) -> None:
    pass


def prove_wrong_input_rejected() -> None:
    wrong_arguments(qr_multiply)
