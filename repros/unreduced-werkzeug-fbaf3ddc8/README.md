# unreduced-werkzeug-fbaf3ddc8: werkzeug: 1 record(s) attributed to fbaf3ddc8, not reduced to a standalone repro

- Records: P30
- Responsible commit: fbaf3ddc8
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 101 (1 records, verified-regression): The removed get_data overlap warning catches signatures that both permit omission of as_text despite returning bytes or str. All four builds accept the original bound method as Callable[[],str], but the actual default returns bytes and its casefold consumer ra Probes: related_overload_independent.py (need third-party packages or did not reproduce standalone).
