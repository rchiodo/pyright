# unreduced-static-frame-4975f4534: static-frame: 1 record(s) attributed to 4975f4534, not reduced to a standalone repro

- Records: P818
- Responsible commit: 4975f4534
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 130 (1 records, verified-regression): len(key) is reached immediately after assigning a built-in tuple, so the new not-Sized warning is false; it is a cascade after a separately valid assignment error caused by the project's narrow annotation (static-frame-independent-audit.json)
