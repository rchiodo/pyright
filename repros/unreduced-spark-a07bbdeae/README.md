# unreduced-spark-a07bbdeae: spark: 4 record(s) attributed to a07bbdeae, not reduced to a standalone repro

- Records: P3553, P3554, P3555, P3552
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on PySpark with pandas/numpy (pandas-stubs) types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 61 (3 records, verified-regression): The original pandas date-Series arithmetic expressions succeed for the extracted real fixture, but #11739 changes .dt.date from Any to Series[date] and adds three false positives for these tests. The diagnostics follow incomplete pandas-stubs overloads and are
- cluster 197 (1 records, verified-regression): The original timestamp-minus-Series result is a Timedelta Series and its floor division by numpy.timedelta64 succeeds in the exercised pandas runtime, but #11739 adds a false operator error on the inferred Series[Any]. The same gradual receiver is accepted as
