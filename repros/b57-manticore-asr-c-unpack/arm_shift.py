# Ledger P129-P134: the result, carry = cpu._shift(...) unpack in Armv7Cpu._SR.
import bitwise


# Mirrors manticore/native/cpu/arm.py: Armv7Cpu._shift and _SR (lines 1615-1621).
class Cpu:
    address_bit_size = 32

    def _shift(cpu, value, _type, amount, carry):
        if _type == 9 and amount != 1:
            amount = 1
        elif _type in range(1, 9):
            amount = bitwise.Operators.EXTRACT(amount, 0, 8)

        if amount == 0:
            return value, carry

        width = cpu.address_bit_size

        if _type in (1, 2):
            return bitwise.ASR_C(value, amount, width)

        raise NotImplementedError("Bad shift value")

    def _SR(cpu, insn_id, dest, op, *rest):
        srtype = insn_id
        carry = op.carry
        if rest and rest[0].type == "register":
            amount = op.amount
            result, carry = cpu._shift(op.read(), srtype, amount, carry)
