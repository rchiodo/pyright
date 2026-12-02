from collections.abc import Iterable

from typing_extensions import definitely_not_a_real_sentinel, sentinel

token = sentinel("token")
reveal_type(token)


def bad_map() -> None:
    reversed(map(str, [1, 2]))


def bad_generator() -> None:
    reversed(value for value in [1, 2])


def bad_iterable(values: Iterable[int]) -> None:
    reversed(values)


def good_list() -> None:
    values = reversed([1, 2])
    reveal_type(values)
    for value in values:
        reveal_type(value)


class OwnReverse:
    def __reversed__(self) -> str:
        return "backwards"


def custom_reverse() -> None:
    reveal_type(reversed(OwnReverse()))
