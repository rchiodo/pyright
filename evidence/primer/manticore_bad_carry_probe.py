from manticore.native.cpu.aarch64 import Aarch64Cpu
from manticore.native.cpu.bitwise import UInt


def bad_carry(cpu: Aarch64Cpu) -> None:
    cpu._add_with_carry(64, 5, 2, "bad")


def invalid_uint() -> None:
    result = UInt("bad", 1)
    reveal_type(result)
