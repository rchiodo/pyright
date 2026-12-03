# unreduced-openlibrary-e73e6c209: openlibrary: 1 record(s) attributed to e73e6c209, not reduced to a standalone repro

- Records: P1254
- Responsible commit: e73e6c209
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 136 (1 records, unverified): A literal-union membership guard precedes the removed optional-key warning. TypedDict inhabitants must be exact dicts, not subclasses, but the public dict-typed converter accepts a self-mutating dict subclass, validates it and internally casts the original obj Probes: openlibrary_independent.py (need third-party packages or did not reproduce standalone).
