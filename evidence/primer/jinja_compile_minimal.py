from collections.abc import Callable

from jinja2 import Environment


def consume(factory: Callable[[str], str]) -> list[str]:
    return factory("Hello {{ name }}").splitlines()


consume(Environment().compile)
