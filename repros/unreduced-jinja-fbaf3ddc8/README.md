# unreduced-jinja-fbaf3ddc8: jinja: 1 record(s) attributed to fbaf3ddc8, not reduced to a standalone repro

- Records: P38
- Responsible commit: fbaf3ddc8
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 102 (1 records, verified-regression): The removed compile overlap warning catches signatures that both permit omission of raw despite returning code or str. All four builds accept the original bound method as Callable[[str],str], but the actual default returns a code object and its splitlines cons Probes: related_overload_independent.py (need third-party packages or did not reproduce standalone).
