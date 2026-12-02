from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING, Any, Generic, TypeVar, reveal_type


T = TypeVar("T")


class Call(Generic[T]):
    def result(self) -> T:
        raise NotImplementedError


class Base:
    @staticmethod
    def run(
        fn: Callable[[], T | Awaitable[T]] | Call[T],
        done_callbacks: Iterable[Call[Any]] | None = None,
    ) -> T:
        raise NotImplementedError


class Unsafe(Base):
    @staticmethod
    def run(
        fn: Callable[[], T] | Call[T],
        done_callbacks: Iterable[Call[T]] | None = None,
    ) -> T:
        if isinstance(fn, Call):
            return fn.result()
        return fn()


class Safe(Base):
    @staticmethod
    def run(
        fn: Callable[[], T | Awaitable[T]] | Call[T],
        done_callbacks: Iterable[Call[Any]] | None = None,
    ) -> T:
        raise NotImplementedError


class PlainBase:
    @staticmethod
    def run(fn: Callable[[], T | Awaitable[T]]) -> T:
        raise NotImplementedError


class PlainUnsafe(PlainBase):
    @staticmethod
    def run(fn: Callable[[], T]) -> T:
        return fn()


def consume(cls: type[Base], fn: Callable[[], int | Awaitable[int]]) -> int:
    value = cls.run(fn)
    if TYPE_CHECKING:
        reveal_type(value)
    return value.bit_length()


async def number() -> int:
    return 7


if __name__ == "__main__":
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            consume(Unsafe, number)
        except AttributeError as error:
            assert "'coroutine' object has no attribute 'bit_length'" in str(error)
            print(type(error).__name__, str(error))
        else:
            raise AssertionError("The invalid override returned an int")
