from typing import reveal_type

from sympy.polys.densebasic import _dmp
from sympy.polys.domains.domain import Er
from sympy.polys.euclidtools import dmp_discriminant, dmp_subresultants
from sympy.polys.polyclasses import DMP_Python


def original_shapes(f: DMP_Python[Er], g: DMP_Python[Er]) -> None:
    raw = dmp_subresultants(f._rep, g._rep, f.lev, f.dom)
    reveal_type(raw)
    converted = list(map(f.per, raw))
    reveal_type(converted)
    discriminant = dmp_discriminant(f._rep, f.lev, f.dom)
    reveal_type(discriminant)
    if f.lev:
        reveal_type(discriminant)
        converted_discriminant = f.new(discriminant, f.dom, f.lev - 1)
        reveal_type(converted_discriminant)


def representation_controls(f: DMP_Python[Er]) -> None:
    valid_univariate = f.per(_dmp([f.dom.one]))
    reveal_type(valid_univariate)
    invalid_scalar = f.new(f.dom.one, f.dom, 0)
    reveal_type(invalid_scalar)


def narrowed_representation_controls(f: DMP_Python[Er]) -> None:
    unadapted = f.per([f.dom.one])
    reveal_type(unadapted)
    discriminant = dmp_discriminant(f._rep, f.lev, f.dom)
    if f.lev and isinstance(discriminant, list):
        guarded = f.new(discriminant, f.dom, f.lev - 1)
        reveal_type(guarded)
