from typing import Any, reveal_type

from prefect import flow


class Result:
    success: bool = True


def dynamic_value() -> Any:
    return Result()


@flow
def work():
    return dynamic_value()


result = work()
reveal_type(result)
assert result.success
