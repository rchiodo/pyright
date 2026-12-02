from collections.abc import Hashable, Iterable, Iterator
from typing import Any, Generator

import ibis.expr.datatypes as dt
from ibis.common.patterns import Any as PatternAny
from ibis.expr.schema import Schema


class GeneratorBase:
    def values(self) -> Generator[int, Any, None]:
        yield 1


class IteratorOverride(GeneratorBase):
    def values(self) -> Iterator[int]:
        return iter((1,))


class IterableLabels:
    def __iter__(self) -> Iterator[Hashable]:
        return iter((1,))


def names(values: Iterable[str]) -> None:
    pass


def truth_values(values: Iterable[bool]) -> None:
    pass


def check_schema(schema: Schema) -> Iterator[tuple[str, dt.DataType]]:
    reveal_type(schema.__iter__)
    return schema


def check_schema_valid(schema: Schema) -> Iterator[tuple[str, dt.DataType]]:
    return iter(schema.items())


def check_pattern(value: PatternAny) -> None:
    args: list[object] = []
    kwargs: dict[str, object] = {}
    args.extend(value)
    kwargs.update(value)
    args.extend([1])
    kwargs.update({"x": 1})


def check_targets(labels: IterableLabels, optional_values: list[bool | None]) -> None:
    names(labels)
    names(["a"])
    truth_values(map(lambda value: value, optional_values))
    truth_values(map(bool, [1]))
