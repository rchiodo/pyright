# unreduced-scikit-learn-b57fefae2-to-ef7d1bf0f: scikit-learn: 2 record(s) attributed to b57fefae2>ef7d1bf0f, not reduced to a standalone repro

- Records: P527, P528
- Responsible commit: b57fefae2>ef7d1bf0f
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 68 (2 records, verified-regression): Two retained KNN argument errors no longer name the concrete dense ndarray alternative witnessed at both sites. Independent static controls accept dense arrays and still reject csc_array; 16 extracted test bodies reach the sites with boolean ndarrays. This is Probes: sklearn_knn_column_mask_independent.py (need third-party packages or did not reproduce standalone).
