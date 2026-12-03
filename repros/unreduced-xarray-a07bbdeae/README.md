# unreduced-xarray-a07bbdeae: xarray: 2 record(s) attributed to a07bbdeae, not reduced to a standalone repro

- Records: P207, P208
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on xarray, numpy and pandas types; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 63 (2 records, verified-regression): False-positive update errors reintroduced by intentional revert #11739: ambiguous fromkeys with an Any value now infers invariant dict[Hashable,Any|None] and rejects a supported update. Exact-parent original-file and partial-Unknown minimal repro reproduce it; Probes: fromkeys_ambiguity_probe.py (need third-party packages or did not reproduce standalone).
