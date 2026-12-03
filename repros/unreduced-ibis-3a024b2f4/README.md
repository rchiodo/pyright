# unreduced-ibis-3a024b2f4: ibis: 1 record(s) attributed to 3a024b2f4, not reduced to a standalone repro

- Records: P1237
- Responsible commit: 3a024b2f4
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 135 (1 records, unverified): Ibis StructValue direct __setstate__ fails the immutable __setattr__ guard for two actual classes, but their pickle round trips bypass it; static verdict undetermined (ibis_struct_state_audit.py)
