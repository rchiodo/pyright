import array
import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import scipy
import scipy.sparse as sp
from scipy.special import expit


ROOT = Path(r"Q:\src\primer-cmp\base\projects\scikit-learn")
MLP_TEST = ROOT / r"sklearn\neural_network\tests\test_mlp.py"
SVM_TEST = ROOT / r"sklearn\svm\tests\test_svm.py"
MLP = ROOT / r"sklearn\neural_network\_multilayer_perceptron.py"
BASE = ROOT / r"sklearn\neural_network\_base.py"
LABEL = ROOT / r"sklearn\preprocessing\_label.py"
MULTICLASS = ROOT / r"sklearn\multiclass.py"
EXTMATH = ROOT / r"sklearn\utils\extmath.py"
DIGITS = ROOT / r"sklearn\datasets\data\digits.csv.gz"
events = []
case = ""

namespace = {
    "__builtins__": __builtins__,
    "np": np,
    "sp": sp,
    "sparse": sp,
    "array": array,
    "logistic_sigmoid": expit,
    "check_is_fitted": lambda _: None,
    "validate_data": lambda estimator, value, **kwargs: value,
    "get_namespace": lambda *values: (np, False),
    "get_namespace_and_device": lambda _, xp=None: (xp or np, False, None),
    "_find_matching_floating_dtype": lambda _, xp: np.float64,
    "indexing_dtype": lambda _: np.int64,
    "_align_api_if_sparse": lambda value: value,
    "_is_numpy_namespace": lambda xp: xp is np,
    "_num_samples": len,
    "is_regressor": lambda _: False,
    "is_classifier": lambda _: True,
    "assert_almost_equal": np.testing.assert_almost_equal,
    "assert_array_equal": np.testing.assert_array_equal,
}


def extract(path, names, class_name=None):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    body = tree.body
    if class_name is not None:
        body = next(node for node in body if isinstance(node, ast.ClassDef) and node.name == class_name).body
    nodes = [copy.deepcopy(node) for node in body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in nodes} == set(names), (path, names)
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.fix_missing_locations(ast.Module(nodes, [])), str(path), "exec"), namespace)
    return {name: namespace[name] for name in names}


extract(EXTMATH, {"safe_sparse_dot"})
extract(BASE, {"inplace_logistic", "inplace_relu"})
namespace["ACTIVATIONS"] = {
    "relu": namespace["inplace_relu"],
    "logistic": namespace["inplace_logistic"],
}
extract(LABEL, {"_inverse_binarize_thresholding"})
label_methods = extract(LABEL, {"inverse_transform"}, "LabelBinarizer")
base_methods = extract(MLP, {"_forward_pass_fast"}, "BaseMultilayerPerceptron")
mlp_methods = extract(MLP, {"predict", "_predict"}, "MLPClassifier")
extract(MULTICLASS, {"_predict_binary", "_threshold_for_binary_predict"})
ovr_methods = extract(MULTICLASS, {"predict"}, "OneVsRestClassifier")


class Labels:
    inverse_transform = label_methods["inverse_transform"]

    def __init__(self, classes, kind):
        self.classes_ = np.asarray(classes)
        self.y_type_ = kind
        self.sparse_input_ = False
        self.pos_label = 1
        self.neg_label = 0


class MLPClassifier:
    _forward_pass_fast = base_methods["_forward_pass_fast"]
    _predict = mlp_methods["_predict"]
    predict = mlp_methods["predict"]

    def __init__(self, *, solver, hidden_layer_sizes, random_state):
        assert solver == "lbfgs" and hidden_layer_sizes == 15
        self.hidden_layer_sizes = hidden_layer_sizes
        self.random_state = random_state

    def fit(self, X, y):
        rng = np.random.RandomState(self.random_state)
        n_features = X.shape[1]
        self.n_layers_ = 3
        self.n_outputs_ = 1
        self.activation = "relu"
        self.out_activation_ = "logistic"
        self.coefs_ = [
            rng.uniform(-0.2, 0.2, (n_features, self.hidden_layer_sizes)),
            rng.uniform(-0.2, 0.2, (self.hidden_layer_sizes, 1)),
        ]
        self.intercepts_ = [np.zeros(self.hidden_layer_sizes), np.zeros(1)]
        self._label_binarizer = Labels(np.unique(y), "binary")
        return self


class DecisionEstimator:
    def __init__(self, *, decision_function_shape, offset=0):
        assert decision_function_shape == "ovr"
        self.offset = offset

    def decision_function(self, X):
        return X[:, 0] + self.offset


class OneVsRestClassifier:
    original_predict = ovr_methods["predict"]

    def __init__(self, estimator):
        self.estimator = estimator

    def fit(self, X, y):
        self.classes_ = np.unique(y)
        binary = len(self.classes_) == 2
        self.label_binarizer_ = Labels(self.classes_, "binary" if binary else "multiclass")
        count = 1 if binary else len(self.classes_)
        self.estimators_ = [DecisionEstimator(decision_function_shape="ovr", offset=i) for i in range(count)]
        return self

    def predict(self, X):
        result = self.original_predict(X)
        events.append(
            {
                "case": case,
                "line": 1203,
                "classes": len(self.classes_),
                "type": f"{type(result).__module__}.{type(result).__qualname__}",
                "dtype": str(result.dtype),
                "shape": list(result.shape),
            }
        )
        return result


def make_blobs(*, centers, random_state):
    rng = np.random.RandomState(random_state)
    return rng.normal(size=(60, 2)), np.arange(60) % centers


digits = np.loadtxt(DIGITS, delimiter=",")
digits = digits[digits[:, -1] < 2][:200]
X = digits[:, :-1]
mins = X.min(axis=0)
ranges = X.max(axis=0) - mins
ranges[ranges == 0] = 1
namespace.update(
    X_digits_binary=(X - mins) / ranges,
    y_digits_binary=digits[:, -1].astype(int),
    MLPClassifier=MLPClassifier,
    OneVsRestClassifier=OneVsRestClassifier,
    make_blobs=make_blobs,
    svm=SimpleNamespace(SVC=DecisionEstimator, NuSVC=DecisionEstimator),
)
mlp_test = extract(MLP_TEST, {"test_sparse_matrices"})["test_sparse_matrices"]
svm_test = extract(SVM_TEST, {"test_decision_function_shape_two_class"})["test_decision_function_shape_two_class"]


def trace(frame, event, result):
    if event == "line" and Path(frame.f_code.co_filename) == MLP_TEST and frame.f_lineno == 660:
        first, second = frame.f_locals["pred1"], frame.f_locals["pred2"]
        events.append(
            {
                "case": case,
                "line": 660,
                "types": [f"{type(value).__module__}.{type(value).__qualname__}" for value in (first, second)],
                "dtypes": [str(first.dtype), str(second.dtype)],
                "shapes": [list(first.shape), list(second.shape)],
                "equal": np.array_equal(first, second),
            }
        )
    return trace


sys.settrace(trace)
try:
    for constructor in (sp.csr_matrix, sp.csr_array):
        case = f"test_sparse_matrices[{constructor.__name__}]"
        mlp_test(constructor)
    case = "test_decision_function_shape_two_class"
    svm_test(42)
finally:
    sys.settrace(None)

mlp_events = [event for event in events if event["line"] == 660]
svm_events = [event for event in events if event["line"] == 1203]
assert len(mlp_events) == 2 and all(event["equal"] for event in mlp_events)
assert all(event["types"] == ["numpy.ndarray", "numpy.ndarray"] for event in mlp_events)
assert len(svm_events) == 4 and {event["classes"] for event in svm_events} == {2, 3}
assert all(event["type"] == "numpy.ndarray" and event["shape"] == [60] for event in svm_events)

revision = subprocess.run(
    ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
status = subprocess.run(
    ["git", "-C", str(ROOT), "status", "--short"], capture_output=True, text=True, check=True
).stdout.strip()
output = {
    "python": sys.version,
    "executable": sys.executable,
    "numpy": np.__version__,
    "scipy": scipy.__version__,
    "project_revision": revision,
    "project_status": status,
    "source_sha256": {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (MLP_TEST, SVM_TEST, MLP, BASE, LABEL, MULTICLASS, EXTMATH, DIGITS)
    },
    "events": events,
    "limitations": [
        "Original test bodies and prediction, conversion, activation and sparse-dot methods were extracted; decorators and the pytest harness were not run.",
        "MLP fitting, SVC/NuSVC fitting and one-vs-rest fitting were replaced with deterministic synthetic model state; no original estimator fit ran.",
        "The digits dataset is original, but its binary filtering and MinMax scaling are reproduced with NumPy rather than the original dataset loader and scaler.",
        "make_blobs uses synthetic random data with the original shapes and class counts, not the original generator.",
        "Namespace selection, input validation and fitted-state checks are substituted.",
        "Python, NumPy and SciPy runtime versions differ from primer's static-analysis environment.",
    ],
}
target = Path(__file__).with_name("sklearn-prediction-messages-runtime.json")
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Passed source-extracted MLP and SVM test bodies with synthetic fitted state.")
print(json.dumps(events, indent=2))
print("Saved", target)
