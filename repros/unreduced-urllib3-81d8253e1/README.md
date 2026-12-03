# unreduced-urllib3-81d8253e1: urllib3: 1 record(s) attributed to 81d8253e1, not reduced to a standalone repro

- Records: P307
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 114 (1 records, verified-regression): The more precise socket.getaddrinfo stub makes an IPv4-filtered fresh slice fail the broader invariant-list return annotation. The original extracted helper produces an independent IPv4 slice, while a genuine shared narrow-list alias admits an incompatible IPv
