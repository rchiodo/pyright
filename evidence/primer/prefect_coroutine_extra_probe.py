from collections.abc import AsyncGenerator, Awaitable, Coroutine, Generator
from typing import Any, Generic, Literal, TypeVar, overload

T = TypeVar("T")


async def make_coroutine() -> int:
    return 1


def consume(value: Coroutine[Any, Any, int]) -> None:
    pass


def check_awaitable(value: Awaitable[int]) -> None:
    consume(value)  # BAD_AWAITABLE


def check_generator(value: Generator[int, None, None]) -> None:
    consume(value)  # BAD_GENERATOR


def check_async_generator(value: AsyncGenerator[int, None]) -> None:
    consume(value)  # BAD_ASYNC_GENERATOR


def check_none() -> None:
    consume(None)  # BAD_NONE


def generic_return(value: T) -> Coroutine[Any, Any, int]:
    return value  # BAD_GENERIC


def optional_return(flag: bool) -> int | Coroutine[Any, Any, int]:  # BAD_MISSING_RETURN
    if flag:
        return 1


def valid() -> None:
    consume(make_coroutine())  # GOOD_COROUTINE


class State(Generic[T]):
    def __init__(self, value: T) -> None:
        self.value = value


def state_union(value: State[T]) -> Coroutine[Any, Any, T] | State[Coroutine[Any, Any, T]] | None:
    return value  # STATE_UNION


class Task:
    @overload
    def __call__(self, *, flag: Literal[True]) -> State[int]: ...

    @overload
    def __call__(self, *, flag: Literal[False]) -> Coroutine[Any, Any, int]: ...

    def __call__(self, *, flag: bool) -> Coroutine[Any, Any, int] | State[Coroutine[Any, Any, int]] | None:  # OVERLOAD_STATE
        raise NotImplementedError
