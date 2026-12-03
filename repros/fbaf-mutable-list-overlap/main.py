from collections.abc import Callable
from typing import Literal, TypeVar, overload

T = TypeVar("T")


class Widget:
    @overload
    def multiselect(
        self, label: str, options: list[T], *, accept_new_options: Literal[False] = False
    ) -> list[T]: ...

    @overload
    def multiselect(
        self, label: str, options: list[T], *, accept_new_options: Literal[True] = True
    ) -> list[T | str]: ...

    def multiselect(
        self, label: str, options: list[T], *, accept_new_options: bool = False
    ) -> list[T] | list[T | str]:
        return options


def mutate_retained_options(widget: Widget) -> int:
    options: list[int] = [1, 2]

    def consume(factory: Callable[[str, list[int]], list[int | str]]) -> list[int | str]:
        return factory("Numbers", options)

    result = consume(widget.multiselect)
    result.append("new")
    return sum(options)


if __name__ == "__main__":
    mutate_retained_options(Widget())
