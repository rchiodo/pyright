# Mirrors manticore/core/smtlib/expression.py (unannotated BitVec operators).
from typing import Union


class BitVec:
    def __init__(self, *, size, **kwargs):
        self.size = size

    def cast(self, value: Union["BitVec", int], **kwargs) -> Union["BitVecConstant", "BitVec"]:
        if isinstance(value, BitVec):
            return value
        return BitVecConstant(size=self.size, value=value)

    def __sub__(self, other):
        return BitVecSub(a=self, b=self.cast(other))

    def __rshift__(self, other):
        return BitVecShiftRight(a=self, b=self.cast(other))

    def __and__(self, other):
        return BitVecAnd(a=self, b=self.cast(other))

    def __rrshift__(self, other):
        return BitVecShiftRight(a=self.cast(other), b=self)

    def __rand__(self, other):
        return BitVecAnd(a=self.cast(other), b=self)


class BitVecConstant(BitVec):
    def __init__(self, *, size: int, value: int, **kwargs):
        super().__init__(size=size, **kwargs)


class BitVecOperation(BitVec):
    def __init__(self, *, size, operands, **kwargs):
        super().__init__(size=size, **kwargs)


class BitVecSub(BitVecOperation):
    def __init__(self, *, a, b, **kwargs):
        super().__init__(size=a.size, operands=(a, b), **kwargs)


class BitVecShiftRight(BitVecOperation):
    def __init__(self, *, a, b, **kwargs):
        super().__init__(size=a.size, operands=(a, b), **kwargs)


class BitVecAnd(BitVecOperation):
    def __init__(self, *, a, b, **kwargs):
        super().__init__(size=a.size, operands=(a, b), **kwargs)


class BitVecSignExtend(BitVecOperation):
    def __init__(self, *, operand, size_dest, **kwargs):
        super().__init__(size=size_dest, operands=(operand,), **kwargs)


class BitVecZeroExtend(BitVecOperation):
    def __init__(self, *, size_dest, operand, **kwargs):
        super().__init__(size=size_dest, operands=(operand,), **kwargs)


class BitVecExtract(BitVecOperation):
    def __init__(self, *, operand, offset, size, **kwargs):
        super().__init__(size=size, operands=(operand,), **kwargs)


