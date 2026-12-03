# unreduced-xarray-3c6d80ab9: xarray: 1 record(s) attributed to 3c6d80ab9, not reduced to a standalone repro

- Records: P206
- Responsible commit: 3c6d80ab9
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on xarray, numpy and pandas types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 110 (1 records, unverified): Lexsort error introduced by #11953 as ndarray joins an existing int|Any|Unknown tuple; #11973 changes only its explanation. int derives from protocol object comparisons; normal sortby paths use arrays, and the general custom-duck input invariant remains unreso
