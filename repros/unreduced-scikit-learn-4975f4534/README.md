# unreduced-scikit-learn-4975f4534: scikit-learn: 2 record(s) attributed to 4975f4534, not reduced to a standalone repro

- Records: P576, P577
- Responsible commit: 4975f4534
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 69 (2 records, verified-regression): an existing false property warning changes rules and becomes newly visible when reportAttributeAccessIssue is disabled but reportFunctionMemberAccess is enabled; the primer default already reported it (sklearn-rule-regression-audit.json)
