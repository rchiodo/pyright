# unreduced-vision-d95fe63b7: vision: 1 record(s) attributed to d95fe63b7, not reduced to a standalone repro

- Records: P149
- Responsible commit: d95fe63b7
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 108 (1 records, verified-regression): A division warning disappears after isinstance narrows a list[int]|int expression to int. A statically accepted list[int] subclass spoofing __class__ as int takes that branch and raises at the original helper and extracted public resize, whereas ordinary sizes
