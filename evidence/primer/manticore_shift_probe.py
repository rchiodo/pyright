from manticore.native.cpu.arm import Armv7Cpu
from manticore.native.cpu.bitwise import ASR_C


def default_carry() -> None:
    result, carry = ASR_C(0xF0, 4, 32)
    reveal_type(result)
    reveal_type(carry)


def no_carry_control() -> None:
    result, carry = ASR_C(0xF0, 4, 32, with_carry=False)
    reveal_type(result)


class ScalarOverrideCpu(Armv7Cpu):
    def _shift(self, value, _type, amount, carry):
        return 7


reveal_type(ScalarOverrideCpu._shift)
