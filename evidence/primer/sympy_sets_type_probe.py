from typing import reveal_type

from sympy import Integers, Interval, Lambda, S, pi, sqrt
from sympy.abc import n
from sympy.sets.contains import Contains
from sympy.sets.fancysets import ImageSet
from sympy.sets.sets import Set


image = ImageSet(Lambda(n, sqrt(pi * n / 2 - 1 + pi / 2)), S.Integers)
reveal_type(image)
image.contains(0)
Contains(0, image)
image_as_set: Set = image
if isinstance(image, Set):
    image.definitely_missing_member()

odd_integers = ImageSet(Lambda(n, 2 * n + 1), Integers)
reveal_type(odd_integers)
odd_integers.intersect(Interval(-10, S.Infinity))
odd_integers_as_set: Set = odd_integers


def declared_membership_contract(value: Set) -> None:
    ((1, 2), 3) in value
    (1, (2, 3)) in value
    (("H", 3), 3) in value
