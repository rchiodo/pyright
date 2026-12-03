# unreduced-manticore-b57fefae2: manticore: 4 record(s) attributed to b57fefae2, not reduced to a standalone repro

- Records: P110, P111, P113, P116
- Responsible commit: b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on Manticore's unannotated symbolic BitVec helpers inferred across modules; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 18 (6 records, MOVED to b57-manticore-asr-c-unpack (verified), verified-regression): Six new BitVecAnd or BitVecShiftRight non-iterable warnings are false for the witnessed original base ARM _shift implementation: its helpers return pairs with the default with_carry=True, although the scalar classes can occur as tuple elements or explicit-fals
- cluster 19 (6 records, MOVED to b57-manticore-asr-c-unpack (verified), verified-regression): ASR_C returns a pair by default, so the additional non-iterable branch is false for the fixed original tests; other warnings already existed at the span (manticore-shift-audit.json)
- cluster 104 (1 records, verified-regression): The existing AArch64 operator error loses the None-plus-int/BitVec intersection explanation. Although nominal int/BitVec multiple inheritance fails, a statically accepted BitVecAnd subclass can spoof __class__ as int and reach the original operation with None
- cluster 105 (1 records, verified-regression): The int-plus-None warning at the second add-with-carry operation disappears as the inferred sum loses its concrete int alternative to Unknown. A constructed string carry is accepted by the unannotated private helper and fails at that exact operation, while a d
- cluster 106 (1 records, verified-regression): An existing AArch64 address-argument warning loses the witnessed int alternative to Unknown; in-memory original-source reveals and a reduced UInt/SInt probe reproduce the same int precision loss at the exact parent and commit. Unknown still permits int and the
- cluster 107 (1 records, verified-regression): the removed outer int + None diagnostic identifies a failure in a constructed symbolic-carry ADD-to-ADC sequence; an inner warning and a later signed-expression warning remain, so this is a qualified diagnostic-precision regression (manticore-entity-independen

Reduction evidence: clusters 18 and 19 (P129-P134, P137-P142) are verified in b57-manticore-asr-c-unpack. The remaining P110/P111/P113/P116 are operator/argument message changes in the AArch64/ARM add-with-carry paths (UInt/SInt/Operators.ITEBV chains on register-file reads); they were not reduced in this pass.
