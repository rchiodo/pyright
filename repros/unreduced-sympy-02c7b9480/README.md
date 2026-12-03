# unreduced-sympy-02c7b9480: sympy: 1 record(s) attributed to 02c7b9480, not reduced to a standalone repro

- Records: P3025
- Responsible commit: 02c7b9480
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 183 (1 records, verified-regression): A DMP finite-coefficient constructor gains a second same-span, same-headline argument warning at 02c; the existing warning now specializes to dmp[MPZ] while the added dmp[Er@DMP] variant adds no distinct operation. The exact parent/commit transition, original
