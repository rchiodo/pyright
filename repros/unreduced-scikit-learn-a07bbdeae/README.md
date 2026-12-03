# unreduced-scikit-learn-a07bbdeae: scikit-learn: 3 record(s) attributed to a07bbdeae, not reduced to a standalone repro

- Records: P638, P639, P640
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 45 (3 records, unverified): Three retained polynomial assertion errors gain gradual dtype alternatives after the revert. Extracted original array-API tests return float32 and float64 ndarrays; separate non-original float32 fixture controls exercise dense, CSR and CSC transform returns. N
