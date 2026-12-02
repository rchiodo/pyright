from typing import assert_type

from jax._src.scipy.linalg import qr, qr_multiply
from jax._src.typing import Array, ArrayLike


def check(a: ArrayLike, c: ArrayLike, pivot: bool) -> None:
    assert_type(qr(a, mode="full"), tuple[Array, Array])
    assert_type(qr(a, mode="full", pivoting=False), tuple[Array, Array])
    assert_type(qr(a, mode="full", pivoting=True), tuple[Array, Array, Array])
    assert_type(qr(a, mode="economic"), tuple[Array, Array])
    assert_type(qr(a, mode="economic", pivoting=True), tuple[Array, Array, Array])
    assert_type(qr(a, mode="full", pivoting=pivot), tuple[Array, Array] | tuple[Array, Array, Array])
    assert_type(qr(a, mode="r"), tuple[Array])
    assert_type(qr(a, mode="r", pivoting=False), tuple[Array])
    assert_type(qr(a, mode="r", pivoting=True), tuple[Array, Array])
    assert_type(qr(a, mode="r", pivoting=pivot), tuple[Array] | tuple[Array, Array])
    assert_type(qr(a), tuple[Array] | tuple[Array, Array] | tuple[Array, Array, Array])
    assert_type(qr(a, False, None, "r", True), tuple[Array] | tuple[Array, Array] | tuple[Array, Array, Array])

    assert_type(qr_multiply(a, c), tuple[Array, Array])
    assert_type(qr_multiply(a, c, mode="left", pivoting=False), tuple[Array, Array])
    assert_type(qr_multiply(a, c, mode="right", pivoting=True), tuple[Array, Array, Array])
    assert_type(qr_multiply(a, c, pivoting=pivot), tuple[Array, Array] | tuple[Array, Array, Array])
    assert_type(qr_multiply(a, c, "left", True), tuple[Array, Array, Array])


def invalid(a: ArrayLike, c: ArrayLike) -> None:
    qr(a, mode="full", pivoting="yes")
    qr_multiply(a, c, pivoting="yes")
    wrong_qr: tuple[Array] = qr(a, mode="full", pivoting=True)
    wrong_multiply: tuple[Array, Array] = qr_multiply(a, c, pivoting=True)
    reveal_type(wrong_qr)
    reveal_type(wrong_multiply)
