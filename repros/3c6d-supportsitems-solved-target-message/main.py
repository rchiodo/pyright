from collections.abc import Iterable
from typing import Protocol, TypeVar


K = TypeVar("K", covariant=True)
V = TypeVar("V", covariant=True)


class SupportsItems(Protocol[K, V]):
    def items(self) -> Iterable[tuple[K, V]]: ...


class Animal: ...


class Cat(Animal): ...


class Dog(Animal): ...


def accept_wide(value: SupportsItems[Animal, Animal]) -> None:
    reveal_type(value.items)


def accept_narrow(value: SupportsItems[Cat, Animal]) -> None:
    pass


def check(bad: dict[Cat, str], valid: dict[Dog, Animal]) -> None:
    accept_wide(bad)
    accept_wide(valid)
    accept_narrow(valid)
