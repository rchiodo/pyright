# unreduced-jax-b57fefae2: jax: 4 record(s) attributed to b57fefae2, not reduced to a standalone repro

- Records: P356, P358, P364, P366
- Responsible commit: b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on JAX's internal modules, numpy and bundled third-party stubs; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 66 (2 records, unverified): The existing tuple-assignment messages drop a top-level Unknown and broaden a scalar alternative to int; the three unpacked locals still contain Unknown. Original tests and 24 vector/scalar/batched flag cases return tuples at the fixed flags, but do not establ Probes: jax_sparse_independent.py (need third-party packages or did not reproduce standalone).
- cluster 116 (1 records, verified-regression): The symmetric linear-solve harness gains an int.T warning although its source-defined (4,4), float32 callback returns a NumPy ndarray in the extracted runtime witness. A four-build probe reproduces the warning on that matrix and separately on a genuinely inval
- cluster 117 (1 records, verified-regression): The new Array|NDArray assignment warning is false for witnessed declared JAX Array and tracer inputs: original _flip_axes preserves the real runtime type and eager/jitted convolutions agree. A standalone source-shaped reduction reproduces the exact-parent tran
