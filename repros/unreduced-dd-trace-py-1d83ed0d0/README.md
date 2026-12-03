# unreduced-dd-trace-py-1d83ed0d0: dd-trace-py: 1 record(s) attributed to 1d83ed0d0, not reduced to a standalone repro

- Records: P1165
- Responsible commit: 1d83ed0d0
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 134 (1 records, verified-regression): the new fallback-attribute warning is false for stock PyMySQL 1.2.0 and 1.2.1 on the selected string fixture, although the updated stub lacks the public method and altered connections can fail (pymysql-compat-audit.json)
