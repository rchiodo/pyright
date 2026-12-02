import json
import sys
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
fixture = HERE / "sklearn_knn_mask_independent.py"
setup, marker, _ = fixture.read_text(encoding="utf-8").partition("\nknn_path = ")
assert marker
scope = {}
exec(compile(setup, str(fixture), "exec"), scope)
np = scope["np"]
source = str(scope["ROOT"] / scope["FILES"]["knn"])
visits = []
case = None


def trace(frame, event, arg):
    if event == "line" and frame.f_code.co_filename == source and frame.f_lineno in (320, 327):
        mask = frame.f_locals["col_mask"]
        assert isinstance(mask, np.ndarray) and mask.dtype == np.dtype(bool) and mask.ndim == 1
        visits.append({"case": case, "line": frame.f_lineno, "type": type(mask).__name__,
                       "dtype": str(mask.dtype), "shape": list(mask.shape)})
    return trace


tests = scope["namespace"]
np.random.seed(123)
cases = []
sys.settrace(trace)
try:
    for missing in (np.nan, -1):
        case = f"zero-nan-{missing!r}"
        tests["test_knn_imputer_zero_nan_imputes_the_same"](missing)
        cases.append(case)
        for weights in ("uniform", "distance"):
            case = f"not-enough-distances-{missing!r}-{weights}"
            tests["test_knn_imputer_not_enough_valid_distances"](missing, weights)
            cases.append(case)
    for weights in ("uniform", "distance"):
        for neighbors in range(1, 6):
            case = f"shape-{weights}-{neighbors}"
            tests["test_knn_imputer_shape"](weights, neighbors)
            cases.append(case)
finally:
    sys.settrace(None)

counts = Counter(visit["line"] for visit in visits)
assert counts == {320: 66, 327: 40} and len(cases) == 16
result = {
    "source": source, "source_sha256": scope["hashes"]["knn"], "python": sys.version,
    "numpy": np.__version__, "scipy": scope["scipy"].__version__,
    "passed_original_test_bodies": cases, "visits_by_line": dict(counts), "visits": visits,
    "limitations": [
        "Original tests and KNN fit/transform methods were extracted from pinned source.",
        "Validation, fitted-state checking, class plumbing and distance calculation use substitutes.",
        "Only ordinary dense operands were witnessed.",
    ],
}
(HERE / "sklearn-knn-column-mask-independent.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Independently replayed", len(cases), "test bodies and", dict(counts))
