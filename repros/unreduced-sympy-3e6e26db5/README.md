# unreduced-sympy-3e6e26db5: sympy: 5 record(s) attributed to 3e6e26db5, not reduced to a standalone repro

- Records: P2451, P2452, P2540, P2990, P3030
- Responsible commit: 3e6e26db5
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 157 (1 records, unverified): Undetermined: accepted custom Expr subclasses returning non-Expr Basic values from _eval_subs reach the original leadterm failure, but their behavior contradicts Expr.subs's declared Expr return for Expr substitutions. The broad Basic._eval_subs annotation per
- cluster 158 (1 records, unverified): Undetermined: accepted custom Expr subclasses returning non-Expr Basic values from _eval_subs reach the original as_leading_term failure, but their behavior contradicts Expr.subs's declared Expr return for Expr substitutions. The broad Basic._eval_subs annotat
- cluster 161 (1 records, verified-regression): The original set-test addition warning remains, but its Basic-plus-Infinity and Basic-plus-NegativeInfinity explanations disappear at exact parent e73e6c209 to 3e6e26db5. Constructed typed Basic addition functions lose both operator checks on the same 187-file
- cluster 178 (1 records, verified-regression): R7 repro w_b.py (parent e73e6c209 clean; 3e6e26db5/main error)
- cluster 186 (1 records, verified-regression): The new SymPy limit leadterm cdir:int warning rejects working SymPy One/NegativeOne inputs on 64 selected original visits. Expr.leadterm is unannotated with cdir=0 and delegates to as_leading_term, which sympifies cdir; the checker-inferred int is narrower tha
