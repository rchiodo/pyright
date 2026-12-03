import asyncio
from collections.abc import Coroutine, Generator


def names(coro: object) -> tuple[object, object]:
    if not asyncio.iscoroutine(coro):
        return None, None
    name = None
    qualname = None
    if hasattr(coro, "__name__"):
        name = coro.__name__
    if hasattr(coro, "__qualname__"):
        qualname = coro.__qualname__
    return name, qualname


def unguarded(coro: object) -> object:
    if asyncio.iscoroutine(coro):
        return coro.__name__
    return None


def generic_guarded(value: object) -> object:
    if hasattr(value, "__name__"):
        return value.__name__
    return None


class Nameless(Coroutine[object, object, None]):
    def __await__(self) -> Generator[object, object, None]:
        if False:
            yield None
        return None

    def send(self, value: object) -> object:
        raise StopIteration

    def throw(self, typ, val=None, tb=None):
        raise typ if val is None else val

    def close(self) -> None:
        pass


async def f() -> None:
    pass


if __name__ == "__main__":
    coro = f()
    try:
        assert names(coro) == ("f", "f")
        print("guarded native coroutine attributes are accessible")
    finally:
        coro.close()
    assert asyncio.iscoroutine(Nameless())
    assert names(Nameless()) == (None, None)
    print("custom coroutine need not have names; unguarded access is unsafe")
