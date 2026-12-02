import ast
from contextlib import redirect_stdout
import hashlib
import io
import json
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace

from numpy.typing import NDArray


HERE = Path(__file__).resolve().parent
COORD = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
setup_path = HERE / "sklearn_target_transform_audit.py"
setup, marker, _ = setup_path.read_text(encoding="utf-8").partition("\nruntime = {}")
assert marker
scope = {"__file__": str(setup_path), "__name__": "independent_target_setup"}
exec(compile(setup, str(setup_path), "exec"), scope)
np = scope["np"]
namespace = scope["namespace"]
validation_path = scope["ROOT"] / r"sklearn\utils\validation.py"
tree = ast.parse(validation_path.read_text(encoding="utf-8"), filename=str(validation_path))
validate, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "validate_data"]
namespace.update({
    "check_array": lambda value, **_kwargs: np.asarray(value),
    "_check_feature_names": lambda *_args, **_kwargs: None,
    "_check_n_features": lambda *_args, **_kwargs: None,
    "get_tags": lambda _estimator: SimpleNamespace(target_tags=SimpleNamespace(required=False)),
})
exec(compile(ast.fix_missing_locations(ast.Module([validate], [])), str(validation_path), "exec"), namespace)

probe_path = COORD / "sklearn_target_transform_user_probe.py"
tree = ast.parse(probe_path.read_text(encoding="utf-8"), filename=str(probe_path))
definitions = [
    node for node in tree.body
    if isinstance(node, ast.ClassDef)
    or (isinstance(node, ast.FunctionDef) and node.name not in {"requires_array_transform", "test"})
]
callbacks = {"Array": NDArray[np.float64]}
exec(compile(ast.Module(definitions, []), str(probe_path), "exec"), callbacks)

target_path = str(scope["ROOT"] / r"sklearn\compose\_target.py")
transformer_path = str(scope["ROOT"] / r"sklearn\preprocessing\_function_transformer.py")
events = []
case = None


def trace(frame, event, result):
    filename = frame.f_code.co_filename
    if filename == str(validation_path) and frame.f_code.co_name == "validate_data":
        if event == "line" and frame.f_lineno == 3032:
            events.append({
                "case": case, "kind": "validation_branch", "caller": frame.f_back.f_code.co_name,
                "X_type": type(frame.f_locals["X"]).__name__, "y": frame.f_locals["y"],
                "no_val_X": frame.f_locals["no_val_X"], "no_val_y": frame.f_locals["no_val_y"],
                "skip_check_array": frame.f_locals["skip_check_array"],
            })
        elif event == "return":
            events.append({"case": case, "kind": "validation_return", "type": type(result).__name__})
    elif event == "line" and filename == target_path and frame.f_lineno in (282, 283):
        events.append({"case": case, "kind": "target", "line": frame.f_lineno,
                       "type": type(frame.f_locals["y_trans"]).__name__})
    elif event == "line" and filename == transformer_path and frame.f_lineno == 242:
        events.append({"case": case, "kind": "transform_input", "type": type(frame.f_locals["X"]).__name__})
    return trace


cases = [
    ("default", None), ("identity", callbacks["identity"]), ("sqrt", lambda value: np.sqrt(value)),
    ("string", callbacks["wrong_string"]), ("string_tuple", callbacks["wrong_tuple"]),
    ("array_tuple", callbacks["wrong_array_tuple"]), ("ndim_string", callbacks["ndim_string"]),
    ("ndim_string_tuple", callbacks["ndim_tuple"]), ("ndim_array_tuple", callbacks["ndim_array_tuple"]),
    ("shaped_string", callbacks["shaped_string"]), ("shaped_string_tuple", callbacks["shaped_tuple"]),
    ("shaped_array_tuple", callbacks["shaped_array_tuple"]),
]
outcomes = {}
sys.settrace(trace)
try:
    for case, callback in cases:
        model = namespace["TransformedTargetRegressor"](
            check_inverse=False, **({} if callback is None else {"func": callback, "inverse_func": callbacks["identity"]})
        )
        try:
            model.fit(scope["X"], scope["y"])
        except AttributeError as error:
            last = traceback.extract_tb(error.__traceback__)[-1]
            outcomes[case] = {"exception": type(error).__name__, "message": str(error),
                              "file": last.filename, "line": last.lineno}
        else:
            outcomes[case] = {"passed": True}
finally:
    sys.settrace(None)

for name in ("default", "identity", "sqrt"):
    assert outcomes[name] == {"passed": True}
for prefix, attribute, line in (("", "ndim", 282), ("ndim_", "shape", 282), ("shaped_", "squeeze", 283)):
    for suffix in ("string", "string_tuple", "array_tuple"):
        outcome = outcomes[prefix + suffix]
        assert outcome["exception"] == "AttributeError" and attribute in outcome["message"]
        assert outcome["file"] == target_path and outcome["line"] == line
for name, _ in cases:
    checks = [event for event in events if event["case"] == name and event["kind"] == "validation_branch"]
    assert len(checks) == 2 and {event["caller"] for event in checks} == {"fit", "transform"}
    assert all(event["X_type"] == "ndarray" and event["y"] == "no_validation"
               and not event["no_val_X"] and event["no_val_y"] and not event["skip_check_array"] for event in checks)
    assert any(event["case"] == name and event["kind"] == "transform_input" and event["type"] == "ndarray"
               for event in events)

minimal_path = HERE / "sklearn_target_transform_minimal_probe.py"
minimal_tree = ast.parse(minimal_path.read_text(encoding="utf-8"), filename=str(minimal_path))
minimal_functions = [node for node in minimal_tree.body if isinstance(node, ast.FunctionDef)]
minimal = {"Array": NDArray[np.float64], "FunctionTransformer": namespace["FunctionTransformer"],
           "reveal_type": lambda _value: None}
exec(compile(ast.Module(minimal_functions, []), str(minimal_path), "exec"), minimal)
value = np.asarray([[1.0], [2.0]], dtype=np.float64)
with redirect_stdout(io.StringIO()):
    minimal["valid"](value)
try:
    minimal["invalid"](value)
except AttributeError as error:
    last = traceback.extract_tb(error.__traceback__)[-1]
    assert last.filename == str(minimal_path) and last.lineno == 30 and "ndim" in str(error)
    minimal_outcomes = {"valid": "passed", "invalid": {"exception": type(error).__name__, "line": last.lineno}}
else:
    raise AssertionError("Invalid callback unexpectedly supplied an array")

result = {
    "python": sys.version, "numpy": np.__version__, "scipy": scope["scipy"].__version__,
    "typed_control_sha256": hashlib.sha256(probe_path.read_bytes()).hexdigest(),
    "source_sha256": scope["source_hashes"],
    "validation_sha256": hashlib.sha256(validation_path.read_bytes()).hexdigest(),
    "outcomes": outcomes, "events": events,
    "minimal_probe_sha256": hashlib.sha256(minimal_path.read_bytes()).hexdigest(),
    "minimal_outcomes": minimal_outcomes,
    "limitations": [
        "Original validation, transformer and target methods were source-extracted, with class bases and decorators altered.",
        "check_array uses np.asarray; feature-name checks, tags, routing, fitted-state and regression use substitutes.",
        "The nine bad callbacks deliberately violate the documented two-dimensional-array return contract.",
        "No full scikit-learn import or pytest ran; only selected valid and deliberately invalid callers were exercised.",
    ],
}
(HERE / "sklearn-target-transform-independent-runtime.json").write_text(
    json.dumps(result, indent=2) + "\n", encoding="utf-8"
)
print("Independent target transformer runtime controls passed")
