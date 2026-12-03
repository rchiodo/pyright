# unreduced-artigraph-d95fe63b7: artigraph: 1 record(s) attributed to d95fe63b7, not reduced to a standalone repro

- Records: P804
- Responsible commit: d95fe63b7
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 129 (1 records, verified-regression): The new unnecessary-isinstance warning flags an intentional tuple validation guard exercised by the project's Any-cast __class_getitem__ test and by multi-argument subscription; the extracted method raises its intended TypeError. The annotated type[V] contract
