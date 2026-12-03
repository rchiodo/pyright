# unreduced-jax-d95fe63b7: jax: 3 record(s) attributed to d95fe63b7, not reduced to a standalone repro

- Records: P333, P334, P332
- Responsible commit: d95fe63b7
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on JAX's internal modules, numpy and bundled third-party stubs; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 65 (2 records, verified-regression): Two existing Pallas grid errors retain their primary diagnostics but drop tuple-and-int intersections, with the original normalized assignment revealing tuple[Never]. A statically accepted constructed tuple subclass spoofs __class__ as int: the real GridSpec s
- cluster 115 (1 records, verified-regression): An existing warning at the einsum optimization conversion disappears as the conditional tuple element type changes from str|tuple[int,...] to Unknown. The old warning was false for ordinary declared optimize values, but a statically accepted str subclass spoof
