# b57-manticore-asr-c-unpack: b57fefae2: ASR_C's general inferred return gains int | BitVecAnd | BitVecShiftRight from nested Operators.EXTRACT inference on BitVec receivers, so unpacking its default tuple (directly or through Armv7Cpu._shift) reports more scalar arms

- Records: P129, P130, P131, P132, P133, P134, P137, P138, P139, P140, P141, P142
- Responsible commit: b57fefae2
- Rule(s): reportGeneralTypeIssues
- Status: verified

## Notes

Mechanism: ASR_C(value, amount, width, with_carry=True) is unannotated and returns (result, carry) or result. Its isinstance/assert preamble plus nested helper calls make callers use the general inferred return rather than call-site return inference, and with_carry is inferred as bool, so the scalar `result` arm is part of the return union. In that general inference, `GetNBits(value >> amount, width)` and `Bit(value, amount - 1)` call Operators.EXTRACT/ZEXTEND on narrowed BitVec receivers whose unannotated __rshift__/__and__ return BitVecShiftRight/BitVecAnd via the annotated self.cast. At parent bd343ad2a those bound-receiver member calls evaluated to Unknown during contextual return inference; at b57fefae2 (#11953, preserve bound receivers during contextual return inference) they use the inferred dunder returns, adding int | BitVecAnd | BitVecShiftRight to `result` and therefore three new 'is not iterable' errors when the default tuple is unpacked. Release a28cce407 matches the parent and main 2981f9f1c matches b57fefae2. Verdict unchanged (verified-regression): with the default with_carry=True, ASR_C always returns a pair, so the new arms are as false as the pre-existing ones for these tests (manticore-shift-audit.json). arm_shift.py mirrors arm.py:1615-1621 (P129-P134), where `result, carry = cpu._shift(...)` unpacks the ASR_C return through the bound _shift method (cpu is the method's self); it flips the same way at main.py's site and at arm_shift.py:36. The real _shift also returns LSL_C/LSR_C/ROR_C/RRX_C results, which this repro omits, so its new `"int" is not iterable` at arm_shift.py:36 is a repro artifact; the ledger records for the arm.py sites are only the BitVecAnd/BitVecShiftRight additions.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
arm_shift.py:25:13 - warning: Instance methods should take a "self" parameter (reportSelfClsParameterName)
arm_shift.py:30:29 - error: "<subclass of int and BitVec>" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVec" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecExtract" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecZeroExtend" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "None" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:9:16 - warning: Instance methods should take a "self" parameter (reportSelfClsParameterName)
main.py:8:21 - information: Type of "bitwise.ASR_C(val, 4, 32)" is "tuple[BitVecExtract | <subclass of int and BitVec> | Unknown | BitVecZeroExtend | BitVec | None, BitVecExtract | BitVec | Unknown] | BitVecExtract | <subclass of int and BitVec> | Unknown | BitVecZeroExtend | BitVec | None"
main.py:9:25 - error: "<subclass of int and BitVec>" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVec" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecExtract" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecZeroExtend" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "None" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
```

## Output on main 2981f9f1ce

```
arm_shift.py:25:13 - warning: Instance methods should take a "self" parameter (reportSelfClsParameterName)
arm_shift.py:30:29 - error: "<subclass of int and BitVec>" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVec" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecAnd" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecExtract" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecShiftRight" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "BitVecZeroExtend" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "None" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:30:29 - error: "int" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
arm_shift.py:9:16 - warning: Instance methods should take a "self" parameter (reportSelfClsParameterName)
main.py:8:21 - information: Type of "bitwise.ASR_C(val, 4, 32)" is "tuple[BitVecExtract | <subclass of int and BitVec> | int | Unknown | BitVecAnd | BitVecZeroExtend | BitVec | BitVecShiftRight | None, BitVecExtract | BitVec | BitVecSignExtend | int | Unknown | BitVecAnd] | BitVecExtract | <subclass of int and BitVec> | int | Unknown | BitVecAnd | BitVecZeroExtend | BitVec | BitVecShiftRight | None"
main.py:9:25 - error: "<subclass of int and BitVec>" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVec" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecAnd" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecExtract" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecShiftRight" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "BitVecZeroExtend" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "None" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:9:25 - error: "int" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
```
