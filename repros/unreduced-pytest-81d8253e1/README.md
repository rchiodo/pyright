# unreduced-pytest-81d8253e1: pytest: 1 record(s) attributed to 81d8253e1, not reduced to a standalone repro

- Records: P60
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 103 (1 records, verified-regression): Qualified subprocess-stub tradeoff: a new bytes-write warning identifies real text-mode failures, but the original default binary mode accepts bytes and the **Any call shape is inferred as IO[str]. The original string-write check was already missed with IO[Any
