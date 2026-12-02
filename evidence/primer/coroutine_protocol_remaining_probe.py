import asyncio
import inspect
from collections.abc import Awaitable, Coroutine, Generator
from typing import Any, IO


class CoroutineParent:
    def convert(self) -> Coroutine[Any, Any, int]:
        raise NotImplementedError


class AwaitableChild(CoroutineParent):
    def convert(self) -> Awaitable[int]:  # BAD_AWAITABLE_OVERRIDE
        raise NotImplementedError


class CoroutineChild(CoroutineParent):
    def convert(self) -> Coroutine[Any, Any, int]:  # GOOD_COROUTINE_OVERRIDE
        raise NotImplementedError


def check_task_coro(coro: Coroutine[Any, Any, int] | Generator[Any, None, int]) -> None:
    inspect.getcoroutinestate(coro)  # BAD_GENERATOR_UNION


def missing_return() -> IO[bytes] | Coroutine[Any, Any, IO[bytes]]:  # BAD_MISSING_RETURN
    pass


class BroadLoop:
    def create_task(self, coro: Coroutine[Any, Any, int] | Generator[Any, None, int]) -> None:
        raise NotImplementedError


class NarrowLoop(BroadLoop):
    def create_task(self, coro: Coroutine[Any, Any, int]) -> None:  # BAD_GENERATOR_OVERRIDE
        raise NotImplementedError


async def produce() -> int:
    return 42


async def check_loop(loop: asyncio.AbstractEventLoop) -> None:
    loop.create_task(1)  # BAD_INT_TASK
    loop.create_task(produce())  # GOOD_TASK
