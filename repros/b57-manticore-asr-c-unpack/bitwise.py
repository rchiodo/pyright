import Operators
from expression import BitVec


def Bit(value, idx):
    return Operators.EXTRACT(value, idx, 1)


def GetNBits(value, nbits):
    if isinstance(value, int):
        return Operators.EXTRACT(value, 0, nbits)
    elif isinstance(value, BitVec):
        if value.size < nbits:
            return Operators.ZEXTEND(value, nbits)
        else:
            return Operators.EXTRACT(value, 0, nbits)


def ASR_C(value, amount, width, with_carry=True):
    if isinstance(amount, int) and isinstance(width, int):
        assert amount <= width
    if isinstance(amount, int):
        assert amount > 0
    if isinstance(amount, int) and isinstance(width, int):
        assert amount + width <= width * 2
    value = Operators.SEXTEND(value, width, width * 2)
    amount = Operators.ZEXTEND(amount, width * 2)
    result = GetNBits(value >> amount, width)
    if with_carry:
        carry = Bit(value, amount - 1)
        return (result, carry)
    else:
        return result
