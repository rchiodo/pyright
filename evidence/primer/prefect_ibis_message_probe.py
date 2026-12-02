import asyncio
from pathlib import Path
from typing import Any, BinaryIO, Coroutine


async def path_bad() -> Coroutine[Any, Any, Path]:
    return Path(".")  # PATH_BAD


async def binary_bad(value: BinaryIO) -> Coroutine[Any, Any, BinaryIO]:
    return value  # BINARY_BAD


async def string_bad() -> Coroutine[Any, Any, str]:
    return "value"  # STRING_BAD


async def path_good() -> Path:
    return Path(".")  # PATH_GOOD


def identity(value: object) -> object:
    return value


def join_bad() -> str:
    return ", ".join(map(identity, [1]))  # JOIN_BAD


def join_good() -> str:
    return ", ".join(map(str, [1, 2]))  # JOIN_GOOD


if __name__ == "__main__":
    from collections.abc import Coroutine as CoroutineABC
    from io import BytesIO

    for value in (Path("."), BytesIO(), "value"):
        assert not isinstance(value, CoroutineABC)
        assert not hasattr(value, "send")
        assert not hasattr(value, "throw")
        assert not hasattr(value, "__await__")
        if not isinstance(value, BytesIO):
            assert not hasattr(value, "close")
    assert asyncio.run(path_bad()) == Path(".")
    assert asyncio.run(path_good()) == Path(".")
    assert join_good() == "1, 2"
    try:
        join_bad()
    except TypeError as exc:
        assert "expected str instance, int found" in str(exc)
        print(f"JOIN_BAD: {type(exc).__name__}: {exc}")
    else:
        raise AssertionError("JOIN_BAD should raise TypeError")
    print("Coroutine member checks and valid controls passed")
