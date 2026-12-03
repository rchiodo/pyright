from expression import BitVec, BitVecExtract, BitVecSignExtend, BitVecZeroExtend

# Mirrors manticore/core/smtlib/operators.py.
def EXTRACT(x, offset, size):
    if isinstance(x, BitVec) and isinstance(offset, BitVec):
        return BitVecExtract(operand=x >> offset, offset=0, size=size)
    elif isinstance(x, BitVec):
        if offset == 0 and size == x.size:
            return x
        return BitVecExtract(operand=x, offset=offset, size=size)
    else:
        return (x >> offset) & ((1 << size) - 1)


def SEXTEND(x, size_src, size_dest):
    if isinstance(x, int):
        if x >= (1 << (size_src - 1)):
            x -= 1 << size_src
        return x & ((1 << size_dest) - 1)
    assert x.size == size_src
    return BitVecSignExtend(operand=x, size_dest=size_dest)


def ZEXTEND(x, size):
    if isinstance(x, int):
        return x & ((1 << size) - 1)
    assert isinstance(x, BitVec) and size - x.size >= 0
    if size - x.size > 0:
        return BitVecZeroExtend(size_dest=size, operand=x)
    else:
        return x


