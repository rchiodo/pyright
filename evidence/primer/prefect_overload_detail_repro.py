from collections.abc import Coroutine
from typing import Any, Generic, Literal, TypeVar, overload

T = TypeVar("T")


class State(Generic[T]):
    def __init__(self, value: T) -> None:
        self.value = value


class Task:
    @overload
    def __call__(self, *, flag: Literal[True]) -> State[int]: ...

    @overload
    def __call__(self, *, flag: Literal[False]) -> Coroutine[Any, Any, int]: ...

    def __call__(self, *, flag: bool) -> Coroutine[Any, Any, int] | State[Coroutine[Any, Any, int]] | None:
        raise NotImplementedError
