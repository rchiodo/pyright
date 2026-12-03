# unreduced-pandas-other: pandas: 21 other false-positive records without a reduced cause

- Records: PA8, PA15, PA16, PA36, PA37, PA41, PA181, PA296, PA331, PA332, PA333, PA334, PA335, PA336, PA337, PA340, PA935, PA938, PA941, PA949, PA1042
- Responsible commit: 
- Rule(s): 
- Status: unreduced

## Notes

Attribution is recorded per record in performance-diagnostic-differences.json (evidence.attribution); no standalone reduction was attempted beyond those replays because the inferred types depend on pandas and numpy.

Most common attribution notes:
- (6 records) All six keys appeared only on main in the one-file analyzer/typeshed cross-swap; the sampled snapshots do not establish an introducing commit. The replay matched keys rather than complete messages.
- (4 records) The RangeIndex key appeared only on main in the three-file cross-swap; the sampled snapshots do not establish its introducing commit. Keys, not complete messages, were matched.
- (2 records) Both keys appeared in every tested parent/typeshed swap and main, but neither appeared in the release selected-file replay; this does not identify a cause.
- (2 records) The two maybe_convert_objects keys were absent in single-file release, 361c8ffc3 and a07bbdeae replays but present in the e8c4d19d3 and d4b91d37b replays. The introducing commit is unknown; intermedia
- (1 records) The normalized key also appears in selected-file replays of the release and the parent typeshed, although it was absent in the original full-project baseline. Its introducing cause is unknown.
- (1 records) This key appeared only on main in the tested snapshots.
