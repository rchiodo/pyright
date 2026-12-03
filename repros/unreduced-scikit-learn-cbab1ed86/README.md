# unreduced-scikit-learn-cbab1ed86: scikit-learn: 1 record(s) attributed to cbab1ed86, not reduced to a standalone repro

- Records: P583
- Responsible commit: cbab1ed86
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 121 (1 records, verified-regression): the new literal-union detail excludes a non-string value admitted by the original private function's equality-based guard; an object-typed union-membership probe loses a real attribute error, while normal public validation rejects that non-string input (sklear
