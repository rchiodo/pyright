# unreduced-scikit-learn-e6d4bda98: scikit-learn: 2 record(s) attributed to e6d4bda98, not reduced to a standalone repro

- Records: P508, P509
- Responsible commit: e6d4bda98
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 67 (2 records, verified-regression): an existing false operator warning gains a tuple-versus-tuple explanation involving Any | Unbound; a valid repeated-bool-guard repro produces that new false operator error on commit/main, not parent (sklearn-gpr-independent-audit.json)
