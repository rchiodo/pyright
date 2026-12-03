# unreduced-pytensor-b57fefae2: pytensor: 6 record(s) attributed to b57fefae2, not reduced to a standalone repro

- Records: P3442, P3455, P3456, P3457, P3466, P3467
- Responsible commit: b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The diagnostics depend on PyTensor's unannotated graph/type classes and numpy; no standalone reduction reproduced the transition.

Clusters (ledger reasons):
- cluster 26 (6 records, verified-regression): Qualified scalar-helper precision loss: at this retained warning, an explicit ndarray return alternative is replaced by Unknown and synthetic variable/ndarray intersections. With a Variable-excluding guard, separate Variable, TensorVariable, and guarded-union Probes: pytensor_prod_item_independent.py, pytensor_shape_constant_independent.py (need third-party packages or did not reproduce standalone).
