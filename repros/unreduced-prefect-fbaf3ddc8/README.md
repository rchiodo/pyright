# unreduced-prefect-fbaf3ddc8: prefect: 2 record(s) attributed to fbaf3ddc8, not reduced to a standalone repro

- Records: P864, P865
- Responsible commit: fbaf3ddc8
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 131 (1 records, verified-regression): Qualified wrong-message detail (same root cause as ID 865, fbaf3ddc8/#11579): Prefect Call[T] is invariant on release and main, so the base Call[T_b] arm forces T_o == T_b while the callable arm needs T_o to include Awaitable[T_b]; release's parameter mismatch
- cluster 132 (1 records, verified-regression): A sync override no longer reports its incompatible generic callable parameter. A reduced model with the same correlated callback shape is diagnosed on release/parent but accepted on commit/main; a base-typed int consumer then receives a coroutine and fails. Ac Probes: prefect_override_minimal.py (need third-party packages or did not reproduce standalone).
