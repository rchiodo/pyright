import ast
import collections
import copy
import hashlib
import json
import sys
from contextlib import nullcontext
from itertools import chain, combinations, combinations_with_replacement
from numbers import Integral
from pathlib import Path

import numpy as np
import scipy
from scipy import sparse
from scipy.special import comb


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\scikit-learn")
IMPLEMENTATION = ROOT / r"sklearn\preprocessing\_polynomial.py"
TESTS = ROOT / r"sklearn\preprocessing\tests\test_polynomial.py"


def validate_data(estimator, value, *, reset=True, **kwargs):
    if sparse.issparse(value):
        result = value.astype(value.dtype if value.dtype in (np.float32, np.float64) else np.float64)
    else:
        array = np.asarray(value)
        result = np.asarray(array, dtype=array.dtype if array.dtype in (np.float32, np.float64) else np.float64)
    if reset:
        estimator.n_features_in_ = result.shape[1]
    else:
        assert estimator.n_features_in_ == result.shape[1]
    return result


def create_expansion(X, interaction_only, deg, n_features, cumulative_size=0):
    choose = combinations if interaction_only else combinations_with_replacement
    columns = list(choose(range(n_features), deg))
    if not columns:
        return None
    dense = X.toarray()
    return sparse.csr_array(
        np.column_stack([np.prod(dense[:, indices], axis=1) for indices in columns]), dtype=X.dtype
    )


def check_is_fitted(estimator):
    assert hasattr(estimator, "n_output_features_")


namespace = {
    "__builtins__": __builtins__, "np": np, "sparse": sparse, "collections": collections,
    "Integral": Integral, "chain": chain, "combinations": combinations,
    "combinations_w_r": combinations_with_replacement, "comb": comb,
    "validate_data": validate_data, "_create_expansion": create_expansion,
    "get_namespace_and_device": lambda X: (np, False, None),
    "supported_float_dtypes": lambda **kwargs: (np.float64, np.float32),
    "_is_numpy_namespace": lambda *args, **kwargs: True,
    "_align_api_if_sparse": lambda value: value, "check_is_fitted": check_is_fitted,
    "assert_allclose": np.testing.assert_allclose, "config_context": lambda **kwargs: nullcontext(),
    "_array_api_for_tests": lambda namespace, device, dtype: (np, None),
    "get_namespace": lambda value: (np, False), "array_device": lambda value: "cpu",
    "move_to": lambda value, **kwargs: value,
}

tree = ast.parse(IMPLEMENTATION.read_text(encoding="utf-8"), filename=str(IMPLEMENTATION))
original = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "PolynomialFeatures")
wanted = {"__init__", "_combinations", "_num_combinations", "powers_", "fit", "transform"}
methods = []
for node in original.body:
    if isinstance(node, ast.FunctionDef) and node.name in wanted:
        node = copy.deepcopy(node)
        node.decorator_list = [
            decorator for decorator in node.decorator_list
            if isinstance(decorator, ast.Name) and decorator.id in {"staticmethod", "property"}
        ]
        methods.append(node)
assert {node.name for node in methods} == wanted
cls = ast.ClassDef(name="PolynomialFeatures", bases=[], keywords=[], body=methods, decorator_list=[])
ast.copy_location(cls, original)
exec(compile(ast.fix_missing_locations(ast.Module([cls], type_ignores=[])), str(IMPLEMENTATION), "exec"), namespace)

tree = ast.parse(TESTS.read_text(encoding="utf-8"), filename=str(TESTS))
wanted = {
    "single_feature_degree3", "two_features_degree3",
    "test_polynomial_features_one_feature", "test_polynomial_features_two_features",
    "test_polynomial_features_array_api_compliance",
}
originals = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted}
assert set(originals) == wanted
for node in originals.values():
    item = copy.deepcopy(node)
    item.decorator_list = []
    exec(compile(ast.fix_missing_locations(ast.Module([item], type_ignores=[])), str(TESTS), "exec"), namespace)


def original_cases(name):
    node = originals[name]
    parametrize = next(
        decorator for decorator in node.decorator_list
        if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
        and decorator.func.attr == "parametrize"
        and isinstance(decorator.args[0], ast.Constant)
        and decorator.args[0].value == "degree, include_bias, interaction_only, indices"
    )
    return eval(compile(ast.Expression(parametrize.args[1]), str(TESTS), "eval"), {"slice": slice})


events = []
transform_returns = []
case = None


def trace(frame, event, arg):
    filename = frame.f_code.co_filename.casefold()
    if event == "return" and filename == str(IMPLEMENTATION).casefold() and frame.f_code.co_name == "transform":
        if arg is not None:
            transform_returns.append({"case": case, "type": type(arg).__name__,
                                      "dtype": str(arg.dtype), "sparse": bool(sparse.issparse(arg))})
    if event == "line" and filename == str(TESTS).casefold() and frame.f_lineno in (679, 750, 1400):
        name = "out_np" if frame.f_lineno == 1400 else "out"
        value = frame.f_locals[name]
        assert isinstance(value, np.ndarray)
        events.append({"line": frame.f_lineno, "case": case, "type": type(value).__name__,
                       "dtype": str(value.dtype), "shape": list(value.shape)})
    return trace


containers = [None, sparse.csr_array, sparse.csr_matrix, sparse.csc_array, sparse.csc_matrix]
completed = collections.Counter()
sys.settrace(trace)
try:
    for function, fixture in (
        ("test_polynomial_features_one_feature", "single_feature_degree3"),
        ("test_polynomial_features_two_features", "two_features_degree3"),
    ):
        for degree, include_bias, interaction_only, indices in original_cases(function):
            for container in containers:
                case = f"{function}:{degree!r}:{include_bias}:{interaction_only}:{getattr(container, '__name__', 'dense')}"
                namespace[function](
                    namespace[fixture](), degree, include_bias, interaction_only, indices, container
                )
                completed[function] += 1
    for degree in (2, (2, 2), 3, (3, 3)):
        for bias in (True, False):
            for interaction in (True, False):
                for dtype in ("float32", "float64"):
                    case = f"array-api:{degree!r}:{bias}:{interaction}:{dtype}"
                    namespace["test_polynomial_features_array_api_compliance"](
                        namespace["two_features_degree3"](), degree, bias, interaction, "numpy", "cpu", dtype
                    )
                    completed["array_api"] += 1
    for function, fixture in (
        ("test_polynomial_features_one_feature", "single_feature_degree3"),
        ("test_polynomial_features_two_features", "two_features_degree3"),
    ):
        degree, include_bias, interaction_only, indices = original_cases(function)[0]
        for container in (None, sparse.csr_array, sparse.csc_array):
            case = f"float32-fixture:{function}:{getattr(container, '__name__', 'dense')}"
            values = tuple(value.astype(np.float32) for value in namespace[fixture]())
            namespace[function](values, degree, include_bias, interaction_only, indices, container)
            completed["float32_fixture"] += 1
finally:
    sys.settrace(None)

counts = collections.Counter(event["line"] for event in events)
assert completed == {
    "test_polynomial_features_one_feature": 40,
    "test_polynomial_features_two_features": 100,
    "array_api": 32,
    "float32_fixture": 6,
}
assert counts == {679: 43, 750: 103, 1400: 32}
assert {event["dtype"] for event in events if event["line"] in (679, 750)} == {"float32", "float64"}
assert {event["dtype"] for event in events if event["line"] == 1400} == {"float32", "float64"}
assert {(item["type"], item["dtype"]) for item in transform_returns if item["case"].startswith("float32-fixture")} >= {
    ("ndarray", "float32"), ("csr_array", "float32"), ("csc_array", "float32")
}
result = {
    "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
    "sources": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (IMPLEMENTATION, TESTS)},
    "completed_cases": dict(completed), "visits_by_line": dict(counts),
    "events": events, "transform_returns": transform_returns,
    "limitations": [
        "Original PolynomialFeatures methods and three original test bodies were source-extracted.",
        "Validation, fitted-state checking, NumPy namespace/device handling, array-API dispatch and sparse alignment were substituted.",
        "The compiled sparse polynomial expansion was replaced by a small dense-combination implementation.",
        "Six additional controls replace the original integer fixture values with float32 arrays; they are not original test parameters.",
        "No full scikit-learn import, original pytest collection, non-NumPy array namespace or real configuration context was used.",
    ],
}
(HERE / "sklearn-polynomial-output-runtime-expanded.json").write_text(
    json.dumps(result, indent=2) + "\n", encoding="utf-8"
)
print("Polynomial runtime:", dict(completed), "visits:", dict(counts))
