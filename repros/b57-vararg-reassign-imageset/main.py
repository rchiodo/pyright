from typing import Iterator


class Expr:
    pass


class Set:
    def __iter__(self) -> Iterator[Expr]:
        raise NotImplementedError


class Integers(Set):
    pass


def _sympify(a):
    return a


class ImageSet(Set):
    def __new__(cls, flambda, *sets):
        sets = [_sympify(s) for s in sets]
        if flambda is None and len(sets) == 1:
            return sets[0]
        return super().__new__(cls)


def Union(*args: Set) -> Set:
    return args[0]


value = ImageSet(lambda n: n + 1, Integers())
reveal_type(value)
Union(value)
