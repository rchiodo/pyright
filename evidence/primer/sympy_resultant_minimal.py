from sympy.external.gmpy import MPZ
from sympy.polys.densebasic import dup
from sympy.polys.domains import ZZ
from sympy.polys.euclidtools import dup_resultant


def use_prs(f: dup[MPZ], g: dup[MPZ]) -> None:
    result, prs = dup_resultant(f, g, ZZ, includePRS=True)
