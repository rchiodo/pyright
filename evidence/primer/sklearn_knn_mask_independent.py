"""Exercise source-extracted KNNImputer paths with selected original tests.

The checkout is unbuilt. Numeric validation and pairwise distances are
substitutes; imputer, mask, constraint, weight, and test bodies are original.
"""

import ast
import copy
import hashlib
import json
import math
import operator
import sys
from abc import ABC, abstractmethod
from collections import Counter
from contextlib import suppress
from numbers import Integral, Real
from pathlib import Path

import numpy as np
import scipy
from scipy import sparse as sp


ROOT = Path(r"Q:\src\primer-cmp\base\projects\scikit-learn")
PERF = Path(r"Q:\perfbench\projects\scikit-learn")
FILES = {
    "knn": r"sklearn\impute\_knn.py",
    "base": r"sklearn\impute\_base.py",
    "tests": r"sklearn\impute\tests\test_knn.py",
    "mask": r"sklearn\utils\_mask.py",
    "missing": r"sklearn\utils\_missing.py",
    "fixes": r"sklearn\utils\fixes.py",
    "constraints": r"sklearn\utils\_param_validation.py",
    "neighbors": r"sklearn\neighbors\_base.py",
}
hashes = {}
for name, relative in FILES.items():
    original = (ROOT / relative).read_bytes()
    assert original == (PERF / relative).read_bytes(), relative
    hashes[name] = hashlib.sha256(original).hexdigest()


def extract_nodes(name, selected, namespace):
    path = ROOT / FILES[name]
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    nodes = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in selected:
            node = copy.deepcopy(node)
            node.decorator_list = []
            nodes.append(node)
    assert {node.name for node in nodes} == selected
    exec(compile(ast.fix_missing_locations(ast.Module(nodes, [])), str(path), "exec"), namespace)


def extract_class(name, class_name, methods, base, namespace):
    path = ROOT / FILES[name]
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    original, = [
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    ]
    body = []
    for node in original.body:
        if isinstance(node, ast.FunctionDef) and node.name in methods:
            node = copy.deepcopy(node)
            node.decorator_list = []
            body.append(node)
    assert {node.name for node in body} == methods
    bases = [ast.Name(id=base, ctx=ast.Load())] if base else []
    reduced = ast.ClassDef(
        name=class_name, bases=bases, keywords=[], body=body, decorator_list=[]
    )
    ast.copy_location(reduced, original)
    exec(compile(ast.fix_missing_locations(ast.Module([reduced], [])), str(path), "exec"), namespace)


namespace = {
    "__builtins__": __builtins__,
    "ABC": ABC,
    "Integral": Integral,
    "Real": Real,
    "abstractmethod": abstractmethod,
    "isnan": math.isnan,
    "math": math,
    "np": np,
    "operator": operator,
    "sp": sp,
    "suppress": suppress,
    "_align_api_if_sparse": lambda x: x,
}
extract_nodes("missing", {"is_scalar_nan"}, namespace)
extract_nodes("fixes", {"_object_dtype_isnan"}, namespace)
extract_nodes("mask", {"_get_dense_mask", "_get_mask"}, namespace)
extract_nodes("neighbors", {"_get_weights"}, namespace)
extract_nodes(
    "constraints",
    {
        "RealNotInt",
        "_Constraint",
        "_InstancesOf",
        "_NoneConstraint",
        "_NanConstraint",
        "_PandasNAConstraint",
        "Interval",
        "MissingValues",
    },
    namespace,
)


def validate_data(estimator, value, *, reset=True, ensure_all_finite=True, **kwargs):
    if sp.issparse(value):
        raise ValueError("sparse arrays are not accepted")
    result = np.array(value, dtype=float, copy=True)
    if result.ndim != 2 or np.isinf(result).any():
        raise ValueError("expected finite two-dimensional numeric data")
    if ensure_all_finite is True and np.isnan(result).any():
        raise ValueError("NaN is not allowed")
    if reset:
        estimator.n_features_in_ = result.shape[1]
    elif result.shape[1] != estimator.n_features_in_:
        raise ValueError("feature count changed")
    return result


def pairwise_distances_chunked(X, Y, *, missing_values, reduce_func, **kwargs):
    # A small numeric substitute for nan-euclidean distances, not sklearn's
    # distance implementation. It permits the original imputer body to run.
    get_mask = namespace["_get_mask"]
    valid = ~get_mask(X[:, None, :], missing_values) & ~get_mask(
        Y[None, :, :], missing_values
    )
    counts = valid.sum(axis=2)
    differences = np.where(valid, X[:, None, :] - Y[None, :, :], 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        distances = np.sqrt((differences**2).sum(axis=2) * X.shape[1] / counts)
    distances[counts == 0] = np.nan
    yield reduce_func(distances, 0)


namespace.update(
    {
        "FLOAT_DTYPES": (np.float64, np.float32, np.float16),
        "validate_data": validate_data,
        "check_is_fitted": lambda estimator: getattr(estimator, "_fit_X"),
        "pairwise_distances_chunked": pairwise_distances_chunked,
        "assert_allclose": np.testing.assert_allclose,
    }
)
extract_class(
    "base",
    "_BaseImputer",
    {"__init__", "_fit_indicator", "_transform_indicator", "_concatenate_indicator"},
    None,
    namespace,
)
extract_class(
    "knn",
    "KNNImputer",
    {"__init__", "_calc_impute", "fit", "transform"},
    "_BaseImputer",
    namespace,
)
KNNImputer = namespace["KNNImputer"]
KNNImputer.fit_transform = lambda self, X: self.fit(X).transform(X)
extract_nodes(
    "tests",
    {
        "test_knn_imputer_shape",
        "test_knn_imputer_zero_nan_imputes_the_same",
        "test_knn_imputer_not_enough_valid_distances",
    },
    namespace,
)

knn_path = str(ROOT / FILES["knn"])
target_lines = {288, 302, 319, 340, 359}
visits = []
case_name = ""


def trace(frame, event, arg):
    if event == "line" and frame.f_code.co_filename == knn_path:
        if frame.f_lineno in target_lines:
            visits.append(
                {
                    "case": case_name,
                    "line": frame.f_lineno,
                    "mask_type": type(frame.f_locals.get("mask")).__name__,
                    "fit_mask_type": type(frame.f_locals.get("mask_fit_X")).__name__,
                }
            )
    return trace


sys.settrace(trace)
np.random.seed(123)
cases = []
try:
    for na in (np.nan, -1):
        case_name = f"zero-nan-{na!r}"
        namespace["test_knn_imputer_zero_nan_imputes_the_same"](na)
        cases.append(case_name)
        for weights in ("uniform", "distance"):
            case_name = f"not-enough-distances-{na!r}-{weights}"
            namespace["test_knn_imputer_not_enough_valid_distances"](na, weights)
            cases.append(case_name)
    for weights in ("uniform", "distance"):
        for neighbors in range(1, 6):
            case_name = f"shape-{weights}-{neighbors}"
            namespace["test_knn_imputer_shape"](weights, neighbors)
            cases.append(case_name)

    normal_visits = list(visits)
    assert set(item["line"] for item in normal_visits) == target_lines
    assert all(
        item["mask_type"] == "ndarray" and item["fit_mask_type"] == "ndarray"
        for item in normal_visits
    )

    class ScalarMarker(float):
        def __array_ufunc__(self, ufunc, method, *inputs, **kwargs):
            if ufunc is np.isnan:
                return np.isnan(float(self))
            if ufunc is np.equal:
                return True
            raise NotImplementedError(ufunc.__name__)

    marker = ScalarMarker(7.0)
    constraint_accepted = namespace["MissingValues"]().is_satisfied_by(marker)
    assert constraint_accepted
    case_name = "custom-float-marker"
    imputer = KNNImputer(missing_values=marker)
    sample = np.array([[1.0, 2.0], [3.0, 4.0]])
    imputer.fit(sample)
    assert isinstance(imputer._mask_fit_X, bool)
    try:
        imputer.transform(sample)
    except TypeError as error:
        marker_error = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError("scalar-mask control unexpectedly succeeded")
    assert "not subscriptable" in marker_error
    marker_visits = visits[len(normal_visits):]
    assert any(item["line"] == 288 and item["mask_type"] == "bool" for item in marker_visits)
finally:
    sys.settrace(None)

result = {
    "python": sys.version,
    "numpy": np.__version__,
    "scipy": scipy.__version__,
    "sources_sha256": hashes,
    "original_test_cases_passed": cases,
    "normal_line_visits": dict(sorted(Counter(item["line"] for item in normal_visits).items())),
    "normal_visits": normal_visits,
    "custom_float_marker": {
        "constraint_accepted": constraint_accepted,
        "fit_mask_type": type(imputer._mask_fit_X).__name__,
        "transform_error": marker_error,
        "visits": marker_visits,
    },
    "limitations": [
        "Source-extracted methods, not a full scikit-learn import or pytest run.",
        "The validation and pairwise-distance functions are numeric substitutes.",
        "The actual MissingValues constraint was invoked separately; the fit decorator was removed.",
        "The custom float subclass deliberately overrides NumPy ufunc comparison.",
    ],
}
output = Path(__file__).with_suffix(".json")
output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("original test cases passed:", len(cases))
print("normal line visits:", result["normal_line_visits"])
print("custom marker:", result["custom_float_marker"])
print("evidence:", output)
