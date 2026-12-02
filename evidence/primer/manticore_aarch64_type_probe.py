from manticore.native.cpu.bitwise import SInt, UInt


def read_int(where: int) -> int:
    return where


def address(base, index):
    base = UInt(base, 64)
    index = SInt(index, 64)
    value = base + index
    reveal_type(value)
    return read_int(value)


def concrete_address() -> int:
    return address(0xF000, 8)
