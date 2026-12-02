import asyncio
from collections.abc import Coroutine
import inspect
import json
import sys


async def produce():
    return 1


async def async_generator():
    yield 1


loop = asyncio.new_event_loop()
future = loop.create_future()
plain = (value for value in [1])
async_gen = async_generator()
coroutine = produce()
try:
    assert inspect.isawaitable(future)
    assert hasattr(future, "__await__")
    assert all(not hasattr(future, name) for name in ("send", "throw", "close"))
    assert all(hasattr(plain, name) for name in ("send", "throw", "close"))
    assert not hasattr(plain, "__await__")
    assert all(not hasattr(async_gen, name) for name in ("send", "throw", "close", "__await__"))
    assert all(not hasattr(None, name) for name in ("send", "throw", "close", "__await__"))
    assert isinstance(coroutine, Coroutine)
    assert all(hasattr(coroutine, name) for name in ("send", "throw", "close", "__await__"))
finally:
    future.cancel()
    plain.close()
    loop.run_until_complete(async_gen.aclose())
    coroutine.close()
    loop.close()
print(json.dumps({
    "python": sys.version,
    "awaitable_future_missing": ["send", "throw", "close"],
    "generator_missing": ["__await__"],
    "async_generator_and_none_missing": ["send", "throw", "close", "__await__"],
    "native_coroutine_has_all": True,
}, indent=2))
