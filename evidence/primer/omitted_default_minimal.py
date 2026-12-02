from collections.abc import Callable
from typing import Literal, overload


@overload
def choose(value: int, *, as_index: Literal[True] = True) -> int: ...
@overload
def choose(value: int, *, as_index: Literal[False] = False) -> str: ...
def choose(value: int, *, as_index: bool = True) -> int | str:
    return value if as_index else str(value)


def consume(factory: Callable[[int], str]) -> str:
    return factory(1).upper()


if __name__ == "__main__":
    consume(choose)
