# unreduced-pip-2e965020b: pip: 1 record(s) attributed to 2e965020b, not reduced to a standalone repro

- Records: P25
- Responsible commit: 2e965020b
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 100 (1 records, verified-regression): The new named-tuple _replace check flags the original redirect fragment propagation, but a normal PreparedRequest stores str and urlparse(None) produces a falsy empty bytes fragment, so the existing guard excludes bytes on these paths. Actual synthetic redirec Probes: pip_websockets_kornia_independent.py (need third-party packages or did not reproduce standalone).
