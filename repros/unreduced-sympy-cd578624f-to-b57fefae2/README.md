# unreduced-sympy-cd578624f-to-b57fefae2: sympy: 1 record(s) attributed to cd578624f>b57fefae2, not reduced to a standalone repro

- Records: P2713
- Responsible commit: cd578624f>b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 169 (1 records, verified-regression): the valid override warning remains, but its base-return detail loses Expr/Basic alternatives; after cd578624f a source-importing mapping consumer loses three useful attribute errors, and an original-example-derived solver produces a non-list value on which app
