# unreduced-scikit-learn-order-dependent: scikit-learn: 1 record(s) attributed to checking-order dependence, not reduced to a standalone repro

- Records: P699
- Responsible commit: 
- Rule(s): 
- Status: unreduced

## Notes

These differences are checking-order dependent: they appear or disappear depending on which project files are analysed first, so they cannot be reproduced by a standalone file.

Clusters (ledger reasons):
- cluster 125 (1 records, unverified): original warning absent at both full-project endpoints; reduced inferred-list self-assignment misses a valid attribute error in both release and main, but does not explain the primer discrepancy (sklearn-subset-narrowing-independent.json)
