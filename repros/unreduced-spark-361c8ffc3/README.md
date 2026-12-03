# unreduced-spark-361c8ffc3: spark: 6 record(s) attributed to 361c8ffc3, not reduced to a standalone repro

- Records: P3549, P3550, P3558, P3559, P3551, P3556
- Responsible commit: 361c8ffc3
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on PySpark with pandas/numpy (pandas-stubs) types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 98 (2 records, verified-regression): Qualified fixed-loop compatibility warning: the six original pandas reference expressions use valid correlation methods, but the loop variable is inferred as str and newly precise Series[Any] receivers expose the Literal contract. Typed valid methods are accep
- cluster 99 (2 records, verified-regression): Two new compatibility diagnostics at a pandas_udf transform expression follow the newly inferred Series multiplication result, but the actual decorated PySpark wrapper accepts a Spark Column and returns a Column at the exercised Python expression boundary. Dec
- cluster 196 (1 records, verified-regression): The original pandas DataFrame.where call succeeds with a Series other operand, but the updated inferred Series result exposes a pandas-stub compatibility warning because that stub omits Series in other. An invalid axis is rejected statically and at runtime; th
- cluster 198 (1 records, verified-regression): The normal original row-mode timer test runs with Row and int expiry, but new Series precision adds an int-argument warning. The uncorrelated declared Row | DataFrame union genuinely includes a Series-producing mismatched pandas-mode invocation that reaches th
