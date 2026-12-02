from typing import Any, Generic, NoReturn, TypeVar, overload, reveal_type

T = TypeVar("T")


class Flow(Generic[T]):
    def __init__(self, value: T) -> None:
        self.value = value

    @overload
    def __call__(self: "Flow[NoReturn]") -> None: ...

    @overload
    def __call__(self: "Flow[T]") -> T: ...

    def __call__(self: "Flow[Any]") -> Any:
        return self.value


def use_gradual(value: Any):
    result = Flow(value)()
    reveal_type(result)
    return result["answer"]


def use_unknown(value):
    result = Flow(value)()
    reveal_type(result)
    return result["answer"]


def use_concrete(value: dict[str, int]):
    result = Flow(value)()
    reveal_type(result)
    return result["answer"]


def use_none():
    result = Flow(None)()
    reveal_type(result)
    return result["answer"]


if __name__ == "__main__":
    runtime_value: Any = {"answer": 42}
    print("Any-backed flow returns", Flow(runtime_value)()["answer"])
    print("unannotated flow returns", use_unknown({"answer": 42}))
    print("concrete flow returns", use_concrete({"answer": 42}))
