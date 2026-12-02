import asyncio
import inspect
import json
import sys
import types


@types.coroutine
def generator_coroutine():
    if False:
        yield
    return 42


async def native_coroutine():
    return 43


async def main():
    loop = asyncio.get_running_loop()
    try:
        loop.create_task(1)
    except TypeError as error:
        bad_task = str(error)
    else:
        raise AssertionError("an integer was accepted as a task")
    generated = generator_coroutine()
    assert inspect.isawaitable(generated) and not hasattr(generated, "__await__")
    try:
        inspect.getcoroutinestate(generated)
    except AttributeError as error:
        generator_inspection = str(error)
    else:
        raise AssertionError("getcoroutinestate unexpectedly accepted a generator")
    assert await loop.create_task(generated) == 42
    assert await loop.create_task(native_coroutine()) == 43
    return {
        "invalid_integer_task_error": bad_task,
        "generator_is_awaitable": True,
        "generator_lacks_await_method": True,
        "generator_inspection_error": generator_inspection,
        "generator_task_result": 42,
        "native_task_result": 43,
    }


result = asyncio.run(main())
result["python"] = sys.version
print(json.dumps(result, indent=2))
