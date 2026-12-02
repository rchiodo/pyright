from __future__ import annotations

from collections.abc import Callable

from werkzeug.wrappers import Request


def bad_consumer(request: Request) -> str:
    def consume(factory: Callable[[], str]) -> str:
        return factory().casefold()

    return consume(request.get_data)


def direct_controls(request: Request) -> None:
    reveal_type(request.get_data())
    reveal_type(request.get_data(as_text=True))
    reveal_type(request.get_data(as_text=False))


def invalid_consumer(request: Request) -> None:
    def needs_int(factory: Callable[[object], int]) -> int:
        return factory(object())

    needs_int(request.get_data)
