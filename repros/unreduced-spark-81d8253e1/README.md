# unreduced-spark-81d8253e1: spark: 1 record(s) attributed to 81d8253e1, not reduced to a standalone repro

- Records: P3557
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on PySpark with pandas/numpy (pandas-stubs) types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 199 (1 records, verified-regression): Updated kafka-python fallback stubs omit api_version_auto_timeout_ms, but the project's declared-compatible kafka-python-ng 2.2.3 constructor accepts and forwards the original keyword. An invalid keyword is rejected on all builds and at runtime. Transport and
