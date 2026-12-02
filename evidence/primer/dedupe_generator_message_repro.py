from typing import Any, Generator, Iterator


def accept_objects(value: Generator[object, Any, None]) -> None:
    reveal_type(value.__iter__)


def accept_ints(value: Generator[int, Any, None]) -> None:
    pass


def strings() -> Generator[str, Any, None]:
    yield "example"


def example(value: Iterator[int]) -> None:
    accept_objects(value)
    accept_objects(strings())
    accept_ints(strings())
