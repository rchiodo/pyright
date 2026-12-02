"""Exercise both in-project implementations of the separable match contract."""
import json
import pathlib
import sys
import types

sys.path.pop(0)
version = types.ModuleType("sympy._version")
version.__version__ = "0+local"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
from sympy import Function, Symbol, dsolve

root = pathlib.Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = root / "sympy" / "solvers" / "ode" / "single.py"
folder = pathlib.Path(__file__).parent
events = []


def trace(frame, event, arg):
    if (event == "line" and pathlib.Path(frame.f_code.co_filename) == source
            and frame.f_lineno in (1277, 1279, 1280)):
        events.append({"line": frame.f_lineno, "class": type(frame.f_locals["self"]).__name__,
                       "m1": type(frame.f_locals["m1"]).__name__, "m2": type(frame.f_locals["m2"]).__name__})
    return trace


x = Symbol("x")
f = Function("f")
cases = [("separable", f(x).diff(x) - f(x)),
         ("separable_reduced", x * f(x).diff(x) + f(x) / (x**2 * f(x) - 1))]
sys.settrace(trace)
for hint, eq in cases:
    print(hint, dsolve(eq, hint=hint, simplify=False))
sys.settrace(None)
assert {e["class"] for e in events} == {"Separable", "SeparableReduced"}
assert all(e["m1"] == "dict" and e["m2"] == "dict" for e in events)
(folder / "sympy_separable_runtime.json").write_text(json.dumps(events, indent=1), encoding="utf-8")
print("all executed match objects were dicts", events)
