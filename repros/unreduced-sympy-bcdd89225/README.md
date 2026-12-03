# unreduced-sympy-bcdd89225: sympy: 3 record(s) attributed to bcdd89225, not reduced to a standalone repro

- Records: P1537, P1538, P2927
- Responsible commit: bcdd89225
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 77 (2 records, verified-regression): Two Quaternion return checks disappear when abstract Expr * Quaternion is inferred as Quaternion. A statically accepted custom Expr subclass wins left multiplication and makes both original methods return Integer instead, while ordinary controls return Quatern
- cluster 174 (1 records, verified-regression): A new set[Rational] argument warning rejects original valid refine scenarios. The original source and tests exercise a set containing Symbol terms with a Zero/One coefficient, contradicting the inferred receiver type; the same-line parent/commit overlay preser
