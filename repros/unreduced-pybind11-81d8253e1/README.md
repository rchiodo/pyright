# unreduced-pybind11-81d8253e1: pybind11: 1 record(s) attributed to 81d8253e1, not reduced to a standalone repro

- Records: P241
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 112 (1 records, verified-regression): A retained false assignment warning describes the unknown-input reversed result as the nominal reversed class rather than an Iterator. Neither describes the project's native Sequence.__reversed__ result correctly; the top-level warning predates this change. A
