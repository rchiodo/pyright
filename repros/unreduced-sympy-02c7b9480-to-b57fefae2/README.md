# unreduced-sympy-02c7b9480-to-b57fefae2: sympy: 9 record(s) attributed to 02c7b9480>b57fefae2, not reduced to a standalone repro

- Records: P1750, P1780, P1781, P1751, P1752, P1802, P1803, P1770, P1809
- Responsible commit: 02c7b9480>b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 49 (3 records, unverified): the message changes inferred union alternatives as well as recursive-alias text; selected successful polynomial operations and unchanged generic Er assignments do not establish the correctness of all changed inferred alternatives (sympy-compatibility-inference
- cluster 82 (2 records, unverified): the message changes inferred union alternatives as well as recursive-alias text; new bit_length warnings in a ZZ cofactor consumer are false for the pinned int runtime but consistent with an MPZ declaration omitting that method (sympy-compatibility-inference-i
- cluster 83 (2 records, unverified): The two assignment messages specialize to the original generic coefficient Er even though witnessed QQ cancellation temporarily converts coefficients to Python ints in ZZ. A concrete clear-denominators probe includes MPQ and MPZ alternatives, and Any or Unknow
- cluster 152 (1 records, unverified): the message changes inferred union alternatives as well as recursive-alias text; ID 1770's full-project baseline matches, but the selected-file release replay has an additional dup[Any] arm (sympy-compatibility-inference-independent-audit.json)
- cluster 153 (1 records, unverified): The normalized factortools record pairs the old dmp message with a different later dup-target message. The old dmp warning is replaced by ID 3015 at 02c, while b57 adds the dup-target warning alongside it. Both describe the same list-to-tuple incompatibility o
