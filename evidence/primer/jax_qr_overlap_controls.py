from typing import Literal, assert_type, overload


@overload
def safe(value: object, *, pivoting: Literal[False] = False) -> int: ...
@overload
def safe(value: object, *, pivoting: Literal[True] = True) -> str: ...
def safe(value: object, *, pivoting: bool = False) -> int | str:
    return "pivoted" if pivoting else 1


@overload
def unsafe(value: int, *, pivoting: Literal[False] = False) -> str: ...
@overload
def unsafe(value: object, *, pivoting: Literal[True] = True) -> int: ...
def unsafe(value: object, *, pivoting: bool = False) -> str | int:
    if not pivoting and isinstance(value, int):
        return "not an integer"
    return 1


def check_safe(value: object, pivoting: bool) -> None:
    assert_type(safe(value), int)
    assert_type(safe(value, pivoting=False), int)
    assert_type(safe(value, pivoting=True), str)
    assert_type(safe(value, pivoting=pivoting), int | str)


def unsafe_consumer(value: object) -> int:
    return unsafe(value) + 1
