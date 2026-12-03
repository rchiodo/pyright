# Mirrors manticore tests/native/test_armv7_bitwise.py:45 and :51 (ledger P137-P142).
import bitwise


class BitwiseTest:
    def test_asr_nocarry(self):
        val = 0x00F0
        reveal_type(bitwise.ASR_C(val, 4, 32))
        result, carry = bitwise.ASR_C(val, 4, 32)
