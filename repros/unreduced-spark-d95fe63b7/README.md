# unreduced-spark-d95fe63b7: spark: 1 record(s) attributed to d95fe63b7, not reduced to a standalone repro

- Records: P3499
- Responsible commit: d95fe63b7
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on PySpark with pandas/numpy (pandas-stubs) types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 195 (1 records, verified-regression): Qualified dynamic-spoof lost check: a statically accepted int subclass overrides __getattribute__ to present a datetime __class__ and reaches the original float assignment; the int-only consumer then fails. An ordinary int works and an invalid string is reject
