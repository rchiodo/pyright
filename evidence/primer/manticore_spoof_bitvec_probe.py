from typing import Self

from manticore.core.smtlib.expression import BitVec, BitVecAnd, BitVecVariable
from manticore.native.cpu.aarch64 import Aarch64Cpu
from manticore.native.cpu.bitwise import UInt
from manticore.core.smtlib import Operators


class SpoofBitVec(BitVecAnd):
    @property
    def __class__(self) -> type[int]:
        return int

    @__class__.setter
    def __class__(self, value: type) -> None:
        raise TypeError("class assignment is unsupported")

    def __and__(self, other: object) -> Self:
        return self


def witness(cpu: Aarch64Cpu) -> None:
    operand = BitVecVariable(size=64, name="spoof")
    value = SpoofBitVec(a=operand, b=operand)
    assert isinstance(value, BitVec)
    assert isinstance(value, int)
    result = UInt(Operators.ZEXTEND(value, 32), 64)
    reveal_type(result)
    cpu._add_with_carry(32, object(), value, 0)
