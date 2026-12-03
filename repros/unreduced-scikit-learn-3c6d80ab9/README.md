# unreduced-scikit-learn-3c6d80ab9: scikit-learn: 1 record(s) attributed to 3c6d80ab9, not reduced to a standalone repro

- Records: P580
- Responsible commit: 3c6d80ab9
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 120 (1 records, verified-regression): an existing protocol warning newly prints an iterator target specialized to the source array type rather than the declared complex/array-conversion target; isolated declared-target and narrower-type controls confirm the detail is wrong, not that the original t
