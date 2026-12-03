# unreduced-sympy-a07bbdeae: sympy: 4 record(s) attributed to a07bbdeae, not reduced to a standalone repro

- Records: P2959, P3021, P3031, P3399
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: unreduced

## Notes

The types involved come from SymPy's large, mostly unannotated class hierarchy (call-site return inference through Basic/Expr, sympify and SymPy's own overloads). Stdlib-only mimics did not reproduce the transition; the evidence is full-project or exact-parent selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 176 (1 records, unverified): the added Basic warning at a generator argument follows broad inferred args; selected tests use expressions and the general invariant is unresolved (sympy-exprtools-independent-audit.json)
- cluster 182 (1 records, unverified): The new polynomial root-filter _prec warning follows Unknown becoming Expr at exact parent e4967c79c to a07bbdeae. Original numeric tests reach the site with numeric magnitudes, but a constructed symbolic extra candidate reaches Abs._prec and raises AttributeE
- cluster 187 (1 records, verified-regression): A nested ConditionSet with Boolean-symbol conditions succeeds at runtime but the original source gains a Boolean | Expr argument warning at conditionset.py:167. Full-project exact parent e4967c79c to a07bbdeae and original-site overlays reproduce the new warni
- cluster 194 (1 records, unverified): The new tensor get_free_indices warning follows Unknown | Tensor becoming Expr | Tensor at exact parent e4967c79c to a07bbdeae. Original contraction tests reach the site with Tensor, but a constructed type-accepted Tensor subclass has doit return zero, causing
