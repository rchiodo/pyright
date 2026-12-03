# unreduced-cki-lib-81d8253e1: cki-lib: 1 record(s) attributed to 81d8253e1, not reduced to a standalone repro

- Records: P240
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 111 (1 records, verified-regression): A new routing_key str | None warning is false on the tested normal decoded Pika delivery path, which supplies a str even for an empty routing key. The broader stub can represent an unencoded Deliver(None), which Pika refuses to encode; this is a bounded compat
