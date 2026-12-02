import importlib.util
import json
import sys
import types
from pathlib import Path


here = Path(__file__).resolve().parent
sys.path = [p for p in sys.path if Path(p).resolve() != here]
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
sys.path.insert(0, str(root))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
from sympy.vector import CoordSys3D
from sympy.vector.functions import express


source = here / "sympy_vector_array_countercontrols.py"
spec = importlib.util.spec_from_file_location("vector_array_countercontrols", source)
assert spec is not None and spec.loader is not None
controls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)
system = CoordSys3D("Control")
other = system.orient_new_axis("Other", 1, system.k)
observed = {}
for label, key, expected_line in (("same", system, 91), ("other", other, 88)):
    controls.KEY = key
    vector = controls.IterableSubstitutingVector(0, system)
    last = []

    def trace(frame, event, arg):
        if frame.f_code is express.__code__ and event == "line":
            last.append(frame.f_lineno)
        return trace

    sys.settrace(trace)
    try:
        express(vector, system, variables=True)
    except TypeError as error:
        assert expected_line in last, (label, last, error)
        observed[label] = {"last_line": last[-1], "error": str(error)}
    else:
        raise AssertionError(f"Expected unsubscriptable result for {label}")
    finally:
        sys.settrace(None)
    assert last[-1] == expected_line

try:
    controls.original_array_invalid_consumer()
except AttributeError as error:
    assert "no_such_array_method" in str(error)
    array_error = str(error)
else:
    raise AssertionError("Expected nonexistent array method to fail")
(here / "sympy-vector-array-counter-runtime.json").write_text(json.dumps({
    "python": sys.version, "vector_subscript_failures": observed, "missing_array_method": array_error,
    "limitations": [
        "The custom vector and Expr subclasses are constructed controls, not original project fixture values.",
        "The generated sympy._version module is injected in memory.",
    ],
}, indent=2), encoding="utf-8")
print("Both custom vector branches and the invalid array consumer failed at the expected operations.")
