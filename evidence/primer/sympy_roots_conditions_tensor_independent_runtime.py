import hashlib
import json
import os
from pathlib import Path
import sys
import traceback
import types


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
FILES = {
    "roots": ROOT / r"sympy\polys\polytools.py",
    "conditions": ROOT / r"sympy\sets\conditionset.py",
    "tensor": ROOT / r"sympy\tensor\tensor.py",
    "root_tests": ROOT / r"sympy\polys\tests\test_polytools.py",
    "condition_tests": ROOT / r"sympy\sets\tests\test_conditionset.py",
    "tensor_tests": ROOT / r"sympy\tensor\tests\test_tensor.py",
}
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import ConditionSet, Poly, S, diag, symbols
from sympy.core.expr import Expr
from sympy.tensor.tensor import Tensor, TensorHead, TensorIndexType, TensorSymmetry, tensor_indices


active_case = None
events = []
pending = {}


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def case_name(frame):
    test_paths = {str(FILES[name]).casefold() for name in ("root_tests", "condition_tests", "tensor_tests")}
    while frame is not None:
        if frame.f_code.co_filename.casefold() in test_paths and frame.f_code.co_name.startswith("test_"):
            return frame.f_code.co_name
        frame = frame.f_back
    return active_case


def trace_lines(frame, event, result):
    filename = frame.f_code.co_filename.casefold()
    line = frame.f_lineno
    locals_ = frame.f_locals
    key = id(frame)
    if event == "line":
        if filename == str(FILES["roots"]).casefold() and line == 4012:
            magnitude = abs(locals_["f_r"])
            events.append(
                {
                    "case": case_name(frame),
                    "kind": "roots",
                    "candidate": str(locals_["r"]),
                    "evaluated": str(locals_["f_r"]),
                    "evaluated_type": type_name(locals_["f_r"]),
                    "magnitude": str(magnitude),
                    "magnitude_type": type_name(magnitude),
                    "has_precision": hasattr(magnitude, "_prec"),
                    "precision": getattr(magnitude, "_prec", None),
                }
            )
        elif filename == str(FILES["conditions"]).casefold() and line == 167:
            replaced = locals_["condition"].xreplace(locals_["reps"])
            record = {
                "case": case_name(frame),
                "kind": "conditions",
                "condition": str(locals_["condition"]),
                "condition_type": type_name(locals_["condition"]),
                "replaced_condition": str(replaced),
                "replaced_condition_type": type_name(replaced),
                "inner_condition": str(locals_["c"]),
                "inner_condition_type": type_name(locals_["c"]),
                "completed": False,
            }
            events.append(record)
            pending[key] = record
        elif filename == str(FILES["conditions"]).casefold() and line == 168 and key in pending:
            record = pending.pop(key)
            record["combined"] = str(locals_["condition"])
            record["combined_type"] = type_name(locals_["condition"])
            record["completed"] = True
        elif filename == str(FILES["tensor"]).casefold() and line == 3288:
            other = locals_["other"]
            record = {
                "case": case_name(frame),
                "kind": "tensor",
                "self": str(locals_["self"]),
                "other": str(other),
                "other_type": type_name(other),
                "contractions_added": bool(locals_["dum1"]),
                "completed": False,
            }
            events.append(record)
            pending[key] = record
        elif filename == str(FILES["tensor"]).casefold() and line == 3290 and key in pending:
            record = pending.pop(key)
            record["free_indices"] = [str(index) for index in locals_["free_ind2"]]
            record["completed"] = True
    elif event == "exception" and key in pending:
        record = pending.pop(key)
        record["error"] = f"{result[0].__name__}: {result[1]}"
    return trace_lines


def trace_calls(frame, event, result):
    if event != "call":
        return None
    filename = frame.f_code.co_filename.casefold()
    name = frame.f_code.co_name
    if (
        (filename == str(FILES["roots"]).casefold() and name == "_which_roots")
        or (filename == str(FILES["conditions"]).casefold() and name == "__new__")
        or (filename == str(FILES["tensor"]).casefold() and name == "_extract_data")
    ):
        return trace_lines
    return None


tests = [
    str(FILES["root_tests"]) + "::test_which_real_roots",
    str(FILES["root_tests"]) + "::test_which_all_roots",
    str(FILES["condition_tests"]) + "::test_CondSet",
    str(FILES["tensor_tests"]) + "::test_tensor_replacement",
]
sys.settrace(trace_calls)
try:
    result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert result == 0, f"Original test run failed: {result}"

x, y = symbols("x y")
a = symbols("a", complex=True)
controls = {}
active_case = "boolean_symbol_control"
sys.settrace(trace_calls)
try:
    combined = ConditionSet(y, y, ConditionSet(x, y < x, S.Reals))
finally:
    sys.settrace(None)
controls["boolean_symbol"] = str(combined)
assert str(combined) == "ConditionSet(x, x & (y < x), Reals)"

class ZeroAntisymmetricTrace(Tensor):
    def doit(self, **hints: object) -> Expr:
        return S.Zero if self.dum else self


index_type = TensorIndexType("L")
i, j = tensor_indices("i j", index_type)
head = TensorHead("A", [index_type, index_type], TensorSymmetry.fully_symmetric(-2))
tensor = head(i, -i)
values = [[0, 1], [-1, 0]]
metric = diag(1, 1)
normal_result = tensor.replace_with_arrays({head(i, j): values, index_type: metric}, [])
assert normal_result == 0
controls["ordinary_antisymmetric_trace"] = str(normal_result)
active_case = "antisymmetric_tensor_subclass_control"
sys.settrace(trace_calls)
try:
    try:
        tensor.replace_with_arrays({ZeroAntisymmetricTrace(head, (i, j)): values, index_type: metric}, [])
    except AttributeError as error:
        controls["antisymmetric_tensor_subclass_error"] = {
            "type": type_name(error),
            "message": str(error),
            "traceback": [
                {"file": entry.filename, "line": entry.lineno, "function": entry.name}
                for entry in traceback.extract_tb(error.__traceback__)
            ],
        }
    else:
        raise AssertionError("Expected the tensor subclass control to reach get_free_indices on a scalar")
finally:
    sys.settrace(None)

active_case = "symbolic_root_candidate_control"
sys.settrace(trace_calls)
try:
    try:
        Poly(x**2 - 1, x).which_all_roots([-1, 1, a])
    except AttributeError as error:
        controls["symbolic_candidate_error"] = {
            "type": type_name(error),
            "message": str(error),
            "traceback": [
                {"file": entry.filename, "line": entry.lineno, "function": entry.name}
                for entry in traceback.extract_tb(error.__traceback__)
            ],
        }
    else:
        raise AssertionError("Expected the symbolic candidate to reach the missing precision attribute")
finally:
    sys.settrace(None)

for kind in ("roots", "conditions", "tensor"):
    assert any(event["kind"] == kind and event["case"].startswith("test_") for event in events), kind
assert any(event["kind"] == "tensor" and event["contractions_added"] and event["completed"] for event in events)
assert any(event["kind"] == "conditions" and event["case"] == "boolean_symbol_control" and event["completed"] for event in events)
assert any(event["kind"] == "roots" and event["case"] == "symbolic_root_candidate_control" and not event["has_precision"] for event in events)
assert any(event["kind"] == "tensor" and event["case"] == "antisymmetric_tensor_subclass_control" and not event["completed"] for event in events)

output = {
    "source_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in FILES.values()},
    "python": sys.version,
    "executable": sys.executable,
    "pytest_arguments": ["-q", "-p", "no:cacheprovider", *tests],
    "pytest_result": int(result),
    "events": events,
    "controls": controls,
    "limitations": [
        "Original source and tests ran with a synthetic version module for missing generated metadata.",
        "The condition replacement and root magnitude are independently recomputed inside the trace from the same immutable expressions.",
        "Original passing tests and constructed controls do not establish all custom-subclass behavior.",
        "The symbolic-root candidate control is documented separately and is not proof of a supported numeric-candidate workflow.",
        "The antisymmetric tensor control uses an explicitly constructed subclass; it does not establish that the standard Tensor.doit returns a scalar.",
    ],
}
target = Path(__file__).parent / "sympy-roots-conditions-tensor-runtime.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Traced", len(events), "events; saved", target)
