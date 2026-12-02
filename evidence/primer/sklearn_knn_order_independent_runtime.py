import ast
import hashlib
import json
import sys
import traceback
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
COORD = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
setup_path = HERE / "sklearn_knn_mask_independent.py"
setup, marker, _ = setup_path.read_text(encoding="utf-8").partition("\nknn_path = ")
assert marker
scope = {"__file__": str(setup_path), "__name__": "independent_knn_order_setup"}
exec(compile(setup, str(setup_path), "exec"), scope)
np = scope["np"]
source = str(scope["ROOT"] / scope["FILES"]["knn"])
namespace = scope["namespace"]
probe_path = COORD / "sklearn_knn_marker_user_probe.py"
tree = ast.parse(probe_path.read_text(encoding="utf-8"), filename=str(probe_path))
classes = [node for node in tree.body if isinstance(node, ast.ClassDef)]
assert {node.name for node in classes} == {"FirstScalarMarker", "SecondScalarMarker"}
markers = {"np": np, "Any": Any}
exec(compile(ast.Module(classes, []), str(probe_path), "exec"), markers)


def qualified(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


events = []
case = None


def trace(frame, event, _):
    if event == "line" and frame.f_code.co_filename == source and frame.f_lineno in (288, 302, 304, 315, 319, 324, 340, 359):
        local = frame.f_locals
        events.append({"case": case, "line": frame.f_lineno,
                       "mask_type": qualified(local.get("mask")),
                       "fit_mask_type": qualified(local.get("mask_fit_X")),
                       "valid_mask_type": qualified(local.get("valid_mask")),
                       "non_missing_fit_type": qualified(local.get("non_missing_fix_X"))})
    return trace


training = np.array([[1.0, 2.0], [3.0, 4.0]])
to_impute = np.array([[7.0, 2.0], [3.0, 4.0]])
outcomes = {}
sys.settrace(trace)
try:
    for case, missing, repair in (
        ("ordinary", 7.0, False),
        ("scalar_transform_mask", markers["SecondScalarMarker"](7.0), False),
        ("scalar_fit_mask", markers["FirstScalarMarker"](7.0), False),
        ("scalar_fit_mask_with_repaired_private_state", markers["FirstScalarMarker"](7.0), True),
    ):
        assert namespace["MissingValues"]().is_satisfied_by(missing)
        model = namespace["KNNImputer"](missing_values=missing, n_neighbors=1)
        model.fit(training)
        fit_type, valid_type = qualified(model._mask_fit_X), qualified(model._valid_mask)
        if repair:
            model._valid_mask = np.ones(training.shape[1], dtype=bool)
        try:
            value = model.transform(to_impute)
        except (TypeError, IndexError) as error:
            last = traceback.extract_tb(error.__traceback__)[-1]
            outcomes[case] = {"exception": type(error).__name__, "message": str(error), "file": last.filename,
                              "line": last.lineno, "fit_mask_type": fit_type, "fit_valid_mask_type": valid_type,
                              "repaired_valid_mask": repair, "constraint_accepted": True}
        else:
            outcomes[case] = {"result": value.tolist(), "fit_mask_type": fit_type, "fit_valid_mask_type": valid_type,
                              "repaired_valid_mask": repair, "constraint_accepted": True}
finally:
    sys.settrace(None)

coord = json.loads((COORD / "sklearn-knn-mask-order-runtime.json").read_text(encoding="utf-8"))
assert coord["typed_control_sha256"] == hashlib.sha256(probe_path.read_bytes()).hexdigest()
assert coord["sources_sha256"] == scope["hashes"]
assert outcomes == coord["outcomes"] and events == coord["events"]
assert outcomes["scalar_transform_mask"]["line"] == 288
assert outcomes["scalar_fit_mask"]["line"] == 315
assert outcomes["scalar_fit_mask_with_repaired_private_state"]["line"] == 324
scalar_indexing = {}
for value in (False, True):
    inverted = np.logical_not(value)
    try:
        inverted[:, 0]
    except IndexError as error:
        scalar_indexing[str(value)] = {"type": qualified(inverted), "error": str(error)}
    else:
        raise AssertionError("A NumPy boolean scalar unexpectedly accepted a two-dimensional index")

result = {
    "python": sys.version, "numpy": np.__version__, "scipy": scope["scipy"].__version__,
    "source_sha256": scope["hashes"], "typed_control_sha256": hashlib.sha256(probe_path.read_bytes()).hexdigest(),
    "outcomes": outcomes, "events": events, "matches_coordinator": True,
    "logical_not_scalar_indexing": scalar_indexing,
    "limitations": [
        "Original KNN, mask and parameter-constraint methods were source-extracted, with validation, class plumbing and distances substituted.",
        "The accepted float subclasses intentionally override NumPy equality and are stateful.",
        "The repaired-private-state case deliberately changes _valid_mask after fit.",
        "No full scikit-learn import or pytest ran; these traces do not exhaust arbitrary dynamic mutation.",
    ],
}
(HERE / "sklearn-knn-order-independent-runtime.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Independent KNN runtime ordering controls passed")
