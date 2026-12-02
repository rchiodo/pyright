"""Bounded search for reachable later ODE matcher failures in the pinned source."""

import importlib
from itertools import product
import json
from pathlib import Path
import sys
import time
import types


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / r"sympy\solvers\ode\ode.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

from sympy import Function, Wild, diff, symbols


ode = importlib.import_module("sympy.solvers.ode.ode")
x, y, z = symbols("x y z", cls=Function)
t = symbols("t")
X, Y, Z = x(t), y(t), z(t)
b, c = (Wild(name, exclude=[X, Y, Z, t]) for name in ("b", "c"))
F2, F3 = Wild("F2"), Wild("F3")
lefts = [X**2, -c - X + Y, X - (t + c) * X, X**2 - c, (t + c) * X]
rights = [Y**3, X**3, -b - X + Y, X - (t + b) * X, Y**2 - b, (t + b) * X]
events = []


def local_trace(frame, event, value):
    if event == "line" and frame.f_lineno in (1596, 1609, 1622):
        state = frame.f_locals
        receiver = state.get("r1")
        observed = {
            "line": frame.f_lineno,
            "receiver_type": type(receiver).__name__,
        }
        r = state.get("r")
        if isinstance(r, dict) and state["F3"] in r:
            argument = ode.collect_const(r[state["F3"]]).match(state["b"] * state["F3"])
            observed["argument_type"] = type(argument).__name__
        events.append(observed)
    return local_trace


def global_trace(frame, event, value):
    if event == "call" and Path(frame.f_code.co_filename) == SOURCE and frame.f_code.co_name == "check_nonlinear_3eq_order1":
        return local_trace
    return None


start = time.monotonic()
prefiltered = []
attempted = []
found = {}
for target, left, right in product((1609, 1622), lefts, rights):
    if time.monotonic() - start > 50:
        break
    expression = Z * left - Y * right if target == 1609 else X * (left - right)
    equation = diff(X, t) - expression
    pattern = diff(X, t) - Z * F2 + Y * F3 if target == 1609 else X * (F2 - F3)
    subject = equation if target == 1609 else diff(X, t) - equation
    matched = subject.match(pattern)
    if not matched or F2 not in matched or F3 not in matched:
        continue
    receiver = ode.collect_const(matched[F2]).match(c * F2)
    argument = ode.collect_const(matched[F3]).match(b * F3)
    wanted = "receiver" if receiver is None else "argument" if argument is None else None
    if wanted is None or f"{target}-{wanted}" in found:
        continue
    candidate = {
        "target": target,
        "wanted": wanted,
        "expression": str(expression),
        "outer_match": str(matched),
    }
    prefiltered.append(candidate)
    equations = [equation, diff(Y, t) - X**3, diff(Z, t) - Y**2]
    events.clear()
    sys.settrace(global_trace)
    try:
        result = ode.classify_sysode(equations, [X, Y, Z])
        outcome = {"returned_type": type(result).__name__, "result": str(result)[:400]}
    except Exception as error:
        outcome = {"exception": type(error).__name__, "message": str(error)}
    finally:
        sys.settrace(None)
    result = {**candidate, "outcome": outcome, "events": list(events)}
    attempted.append(result)
    for event in events:
        if event["line"] == target and event.get(f"{wanted}_type") == "NoneType":
            found[f"{target}-{wanted}"] = result
    if len(found) == 4:
        break
payload = {
    "python_version": sys.version,
    "searched_seconds": round(time.monotonic() - start, 3),
    "prefiltered": prefiltered,
    "attempted": attempted,
    "found": found,
    "limits": [
        "This finite search uses engineered Wild-name collisions and is not exhaustive.",
        "A line trace observes entry; the extra matching call inspects the argument before the original update.",
        "classify_sysode and original matcher code execute directly, not the public dsolve entry point.",
    ],
}
path = HERE / "sympy-ode-branch-search.json"
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("Prefiltered", len(prefiltered), "found", list(found), "in", payload["searched_seconds"], "seconds:", path)
