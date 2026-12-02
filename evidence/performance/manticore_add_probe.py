from manticore.core.smtlib.expression import BoolVariable
from manticore.native.cpu.bitwise import UInt


def original_types():
    a = UInt(1, 64)
    b = UInt(2, 64)
    carry = UInt(BoolVariable(name="carry"), 64)
    reveal_type(a)
    reveal_type(b)
    reveal_type(carry)
    return a + b + carry


def multiple_optional(a: int | None, b: int | None, carry: int | None):
    return a + b + carry


def optional_carry(a: int, b: int, carry: int | None):
    return a + b + carry
