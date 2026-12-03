# unreduced-ppb-vector-3960102e0: ppb-vector: 1 record(s) attributed to 3960102e0, not reduced to a standalone repro

- Records: P245
- Responsible commit: 3960102e0
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 113 (1 records, verified-regression): The existing broad-dict argument warning gains an identical VectorLikeDict rejection detail twice. An exact-parent source-shaped conditional TypedDict union reproduces the redundant second line, while a version-resolved conditional emits it once. This is only
