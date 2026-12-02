# pyright: strict

from typing import Any, Generator, Iterator, reveal_type

from sympy.series.sequences import SeqBase


class AnySequence(SeqBase):
    def __iter__(self) -> Iterator[Any]:
        return iter(())


class IntSequence(SeqBase):
    def __iter__(self) -> Iterator[int]:
        return iter(())


def compare_unknown_and_any(base: SeqBase, explicit_any: Generator[Any, Any, None]) -> None:
    unknown_value = next(base.__iter__())
    any_value = next(explicit_any)
    reveal_type(unknown_value)
    reveal_type(any_value)
    unknown_value.missing()
    any_value.missing()
