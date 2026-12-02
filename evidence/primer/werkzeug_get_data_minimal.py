from collections.abc import Callable

from werkzeug.wrappers import Request


def consume(factory: Callable[[], str]) -> str:
    return factory().casefold()


request = Request.from_values(method="POST", data=b"Hello")
consume(request.get_data)
