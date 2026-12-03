# Mimics prefect.flows.Flow.__call__ overloads and prefect's async_dispatch decorator.
from typing import Any, Callable, Coroutine, Generic, NoReturn, ParamSpec, TypeVar, Union, overload

P = ParamSpec("P")
R = TypeVar("R")
T = TypeVar("T")


class Flow(Generic[P, R]):
    def __init__(self, fn: Callable[P, R]) -> None:
        self.fn = fn

    @overload
    def __call__(self: "Flow[P, NoReturn]", *args: P.args, **kwargs: P.kwargs) -> None: ...
    @overload
    def __call__(self: "Flow[P, Coroutine[Any, Any, T]]", *args: P.args, **kwargs: P.kwargs) -> Coroutine[Any, Any, T]: ...
    @overload
    def __call__(self: "Flow[P, T]", *args: P.args, **kwargs: P.kwargs) -> T: ...
    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.fn(*args, **kwargs)


class Task(Generic[P, R]):
    def __init__(self, fn: Callable[P, R]) -> None:
        self.fn = fn

    @overload
    def __call__(self: "Task[P, Coroutine[Any, Any, T]]", *args: P.args, **kwargs: P.kwargs) -> Coroutine[Any, Any, T]: ...
    @overload
    def __call__(self: "Task[P, T]", *args: P.args, **kwargs: P.kwargs) -> T: ...
    @overload
    def __call__(self: "Task[P, NoReturn]", *args: P.args, **kwargs: P.kwargs) -> None: ...  # pyright: ignore[reportOverlappingOverload]
    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.fn(*args, **kwargs)


def task(fn: Callable[P, R]) -> Task[P, R]:
    return Task(fn)


def flow(fn: Callable[P, R]) -> Flow[P, R]:
    return Flow(fn)


def async_dispatch(async_impl: Callable[P, Coroutine[Any, Any, R]]) -> Callable[[Callable[P, R]], Callable[P, Union[R, Coroutine[Any, Any, R]]]]:
    def decorator(sync_fn: Callable[P, R]) -> Callable[P, Union[R, Coroutine[Any, Any, R]]]:
        return sync_fn
    return decorator


async def aquery(q: str) -> Any:
    return [q]


@task
@async_dispatch(aquery)
def query(q: str) -> Any:
    return [q]


# Case 1 (Prefect None-receiver records): flow returning an Unknown value.
def test_unknown_result(orch) -> None:  # unannotated pytest fixture: orch is Unknown
    @flow
    def my_flow():
        return orch.run_build()

    result = my_flow()
    print(result["answer"])


# Case 2 (Prefect BigQuery unused-coroutine records): flow returning an async_dispatch result.
def test_dispatch_result(credentials) -> None:
    @flow
    def my_flow():
        return query(credentials)

    my_flow()


if __name__ == "__main__":
    class Orch:
        def run_build(self) -> dict[str, int]:
            return {"answer": 42}

    test_unknown_result(Orch())
    test_dispatch_result("creds")





