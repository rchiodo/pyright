# unreduced-xarray-order-dependent: xarray: 1 record(s) attributed to checking-order dependence, not reduced to a standalone repro

- Records: P175
- Responsible commit: 
- Rule(s): 
- Status: unreduced

## Notes

These differences are checking-order dependent: they appear or disappear depending on which project files are analysed first, so they cannot be reproduced by a standalone file.

Clusters (ledger reasons):
- cluster 109 (1 records, verified-regression): The removed _replace data-argument warning was false on witnessed ndarray-backed unstack calls because the inferred int parameter is wrong; the separate dims warning remains. In 16-file exact-parent and b57fefae2 overlays, data narrows from ndarray[tuple[int],
