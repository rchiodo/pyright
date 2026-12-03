# unreduced-scikit-learn-b57fefae2: scikit-learn: 15 record(s) attributed to b57fefae2, not reduced to a standalone repro

- Records: P514, P515, P516, P517, P518, P522, P754, P755, P418, P505, P611, P637, P698, P743, P752
- Responsible commit: b57fefae2
- Rule(s): 
- Status: unreduced

## Notes

The 24 TransformedTargetRegressor/FunctionTransformer records (P714-P737) were reduced and verified in b57-sklearn-functiontransformer-self-transform; the 14 learning_curve records (P591-P593, P595-P605) were reduced and verified in b57-sklearn-learning-curve-train-sizes. The diagnostics depend on numpy/scipy/pandas stubs and scikit-learn's unannotated validation helpers inferred across many modules; no stdlib-only reduction reproduced the transition.

Clusters (ledger reasons):
- [moved to b57-sklearn-functiontransformer-self-transform] cluster 4 (15 records, verified-regression): fixed scikit-learn test call uses an ndarray at squeeze; newly inferred str/tuple branches are false for the selected test inputs and source-extracted witness (sklearn-squeeze-audit.json)
- [moved to b57-sklearn-learning-curve-train-sizes] cluster 6 (14 records, verified-regression): pre-existing tuple-size diagnostic now incorrectly describes the learning_curve first result as float64; selected fractional inputs return integer arrays and an independent type consumer shows the wrong inference (sklearn-learning-curve-audit.json)
- [moved to b57-sklearn-functiontransformer-self-transform] cluster 12 (9 records, verified-regression): Nine new ndim, shape and squeeze warnings are false for witnessed documented ndarray/identity-transformer paths. An independent minimal typed caller reproduces all nine on b57/main but none on release/parent; extracted original methods execute the valid case s
- cluster 20 (6 records, verified-regression): existing sparse-mask diagnostic loses bool_ dtype precision to Any in a contextual replay; synthetic incompatible int-array consumers lose their errors, while the existing warning and dense-union changes are not adjudicated (sklearn-mask-precision-independent.
- cluster 70 (2 records, verified-regression): the selected original multilabel prediction returns a float64 ndarray accepted by np.log, not a string; exact original-file and full-project replays show the new false diagnostics (sklearn-message-mlp-search-audit.json)
- cluster 118 (1 records, verified-regression): existing gzip helper warning now incorrectly infers Never for **kwargs that can carry a real description string; selected original pytest parameters omit that keyword (sklearn-dataset-never-audit.json)
- cluster 119 (1 records, unverified): a reduced fixture reproduces the exact override message and infers float64 for an anisotropic branch whose original extracted methods return float32 for a custom ndarray subclass, but the complete union also includes an incomplete dtype and no new downstream m
- cluster 122 (1 records, verified-regression): existing spline mask warning adds a bool alternative that produces a false ndim warning on the selected validated NumPy paths; the original warning and Any/Incomplete change are not adjudicated (sklearn-spline-mask-independent.json)
- cluster 123 (1 records, unverified): contextual CSC mask precision is lost, but the original test constructs a dense mask and a synthetic CSC mask fails at repeat before the post-repeat consumer; other changes remain unjudged (sklearn-polynomial-mask-independent.json)
- cluster 124 (1 records, unverified): None appears in the original generator's first yield, but both tested None paths fail before later marked yields; tuple-alternative correspondence and general verdict remain unresolved, and the selected-file parent message differs from the full-project parent
- cluster 126 (1 records, verified-regression): SimpleImputer sparse branch: missing_mask is _get_mask(sparse X), which constructs a sparse mask or raises; it cannot be bool (sklearn_mask_runtime.py and source)
- cluster 127 (1 records, verified-regression): the selected original default call returns a float64 memmap, not the tuple branch in the new assignment warning; full-project and selected-file parent/commit replays confirm the transition, while a standalone reduction already warns on the parent (sklearn-memm
