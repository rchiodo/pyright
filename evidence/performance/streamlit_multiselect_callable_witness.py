from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from streamlit.dataframe_util import OptionSequence
from streamlit.elements.widgets.multiselect import MultiSelectMixin


T = TypeVar("T")


class RetainingWidget(MultiSelectMixin):
    def _multiselect(
        self, label: str, options: OptionSequence[T], *args: Any, **kwargs: Any
    ) -> list[T] | list[T | str]:
        if isinstance(options, list):
            return options
        raise ValueError("This constructed widget accepts lists only")


def mutable_consumer(widget: MultiSelectMixin) -> list[int | str]:
    def consume(factory: Callable[[str, list[int]], list[int | str]]) -> list[int | str]:
        values = factory("Numbers", [1, 2])
        values.append("new")
        return values

    return consume(widget.multiselect)


def direct_controls(widget: MultiSelectMixin) -> None:
    reveal_type(widget.multiselect("Numbers", [1, 2]))
    reveal_type(widget.multiselect("Numbers", [1, 2], accept_new_options=True))
    reveal_type(widget.multiselect("Numbers", [1, 2], accept_new_options=False))


def invalid_invariant(values: list[int]) -> list[int | str]:
    return values


def valid_copy(values: list[int]) -> list[int | str]:
    return list(values)


def mutate_retained_options(widget: MultiSelectMixin) -> int:
    options: list[int] = [1, 2]

    def consume(factory: Callable[[str, list[int]], list[int | str]]) -> list[int | str]:
        return factory("Numbers", options)

    result = consume(widget.multiselect)
    result.append("new")
    return sum(options)
