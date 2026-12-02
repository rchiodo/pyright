from typing import reveal_type

from sympy.external.gmpy import MPQ
from sympy.polys.densearith import dmp_mul_ground
from sympy.polys.densebasic import dmp
from sympy.polys.domains import ZZ
from sympy.polys.domains.domain import Domain


def controls(f: dmp[MPQ], c: MPQ, domain: Domain[MPQ]) -> None:
    result = dmp_mul_ground(f, c, 0, domain)
    reveal_type(result)
    dmp_mul_ground("invalid polynomial", c, 0, domain)
    dmp_mul_ground(f, c, 0, ZZ)
