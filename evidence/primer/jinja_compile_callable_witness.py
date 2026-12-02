from __future__ import annotations

from collections.abc import Callable

from jinja2 import Environment


def bad_consumer(environment: Environment) -> list[str]:
    def consume(factory: Callable[[str], str]) -> list[str]:
        return factory("Hello {{ name }}").splitlines()

    return consume(environment.compile)


def direct_controls(environment: Environment) -> None:
    reveal_type(environment.compile("Hello"))
    reveal_type(environment.compile("Hello", raw=True))
    reveal_type(environment.compile("Hello", raw=False))


def invalid_consumer(environment: Environment) -> None:
    def needs_int(factory: Callable[[object], int]) -> int:
        return factory(object())

    needs_int(environment.compile)
