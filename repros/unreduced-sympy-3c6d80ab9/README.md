# unreduced-sympy-3c6d80ab9: sympy: 1 record(s) attributed to 3c6d80ab9, not reduced to a standalone repro

- Records: P2457
- Responsible commit: 3c6d80ab9
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 159 (1 records, verified-regression): the existing iterator-override error newly prints Any in the nested generator target although the base return is Unknown; an Iterator[int] control changes only that displayed target to int (sympy-sequence-independent-audit.json)
