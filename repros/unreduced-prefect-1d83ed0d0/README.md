# unreduced-prefect-1d83ed0d0: prefect: 1 record(s) attributed to 1d83ed0d0, not reduced to a standalone repro

- Records: P908
- Responsible commit: 1d83ed0d0
- Rule(s): 
- Status: unreduced

## Notes

No standalone reduction reproduced the release/main transition; the evidence is full-project or selected-file replays recorded in the ledger.

Clusters (ledger reasons):
- cluster 133 (1 records, verified-regression): the existing overload error loses its invariant State type-parameter and None-branch explanations without a truncation marker; the top-level error remains (prefect-coroutine-extra-audit.json) Probes: prefect_coroutine_extra_probe.py, prefect_overload_detail_repro.py (need third-party packages or did not reproduce standalone).
