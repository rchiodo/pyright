"""Probe whether later ODE matcher failures can survive the earlier matcher."""

import importlib
from collections import Counter
from itertools import product
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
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

from sympy import Function, Wild, cos, diff, exp, sin, symbols


ode = importlib.import_module("sympy.solvers.ode.ode")
x, y, z = symbols("x y z", cls=Function)
t = symbols("t")
X, Y, Z = x(t), y(t), z(t)
b, c = (Wild(name, exclude=[X, Y, Z, t]) for name in ("b", "c"))
F2, F3 = Wild("F2"), Wild("F3")
bad = [
    X**2 - c,
    -c - X + Y,
    X - (t + c) * X,
    (t + c) * X,
    sin(X) - c,
    exp(X) - c,
    Y**2 - b,
    -b - X + Y,
    X - (t + b) * X,
    (t + b) * X,
    cos(Y) - b,
    exp(Y) - b,
]
good = [X**2, Y**3, X * Y, sin(X), cos(Y), X + Y, X**2 + Y**2]
events = []


def local_trace(frame, event, value):
    if event == "line" and frame.f_lineno in (1596, 1609, 1622):
        state = frame.f_locals
        receiver = state.get("r1")
        outer = state.get("r")
        argument = None
        if isinstance(outer, dict) and state["F3"] in outer:
            argument = ode.collect_const(outer[state["F3"]]).match(state["b"] * state["F3"])
        events.append(
            {
                "line": frame.f_lineno,
                "receiver_type": type(receiver).__name__,
                "argument_type": type(argument).__name__,
            }
        )
    return local_trace


def global_trace(frame, event, value):
    if (
        event == "call"
        and Path(frame.f_code.co_filename) == SOURCE
        and frame.f_code.co_name == "check_nonlinear_3eq_order1"
    ):
        return local_trace
    return None


start = time.monotonic()
budget = 75.0
checked = 0
late_bad = 0
early_safe = 0
early_rejection = Counter()
attempted = []
found = {}
for target, pair in product((1609, 1622), product(bad, good)):
    if time.monotonic() - start > budget:
        break
    for left, right in (pair, pair[::-1]):
        if time.monotonic() - start > budget:
            break
        expression = Z * left - Y * right if target == 1609 else X * (left - right)
        equation = diff(X, t) - expression
        late_pattern = diff(X, t) - Z * F2 + Y * F3 if target == 1609 else X * (F2 - F3)
        late_subject = equation if target == 1609 else diff(X, t) - equation
        later = late_subject.match(late_pattern)
        checked += 1
        if not later or F2 not in later or F3 not in later:
            continue
        late_receiver = ode.collect_const(later[F2]).match(c * F2)
        late_argument = ode.collect_const(later[F3]).match(b * F3)
        if late_receiver is not None and late_argument is not None:
            continue
        late_bad += 1
        earlier = equation.match(diff(X, t) - (F2 - F3))
        if not earlier or F2 not in earlier or F3 not in earlier:
            early_rejection["missing_outer_match_or_keys"] += 1
            continue
        early_receiver = ode.collect_const(earlier[F2]).match(c * F2)
        early_argument = ode.collect_const(earlier[F3]).match(b * F3)
        if early_receiver is None or early_argument is None:
            early_rejection[
                "both_none" if early_receiver is None and early_argument is None
                else "receiver_none" if early_receiver is None else "argument_none"
            ] += 1
            continue
        combined = {**early_receiver, **early_argument}
        if not all(key in combined for key in (c, F2, F3)):
            missing = ",".join(str(key) for key in (c, F2, F3) if key not in combined)
            early_rejection[f"missing_keys:{missing}"] += 1
            continue
        early_safe += 1
        equations = [equation, diff(Y, t) - X**3, diff(Z, t) - Y**2]
        events.clear()
        sys.settrace(global_trace)
        try:
            value = ode.classify_sysode(equations, [X, Y, Z])
            outcome = {"returned_type": type(value).__name__}
        except Exception as error:
            frames = traceback.extract_tb(error.__traceback__)
            origin = next((frame for frame in reversed(frames) if Path(frame.filename) == SOURCE), None)
            outcome = {
                "exception_type": type(error).__name__,
                "message": str(error),
                "source_line": origin.lineno if origin else None,
            }
        finally:
            sys.settrace(None)
        result = {
            "target": target,
            "expression": str(expression),
            "early_match": str(earlier),
            "late_match": str(later),
            "prefilter_late_receiver": type(late_receiver).__name__,
            "prefilter_late_argument": type(late_argument).__name__,
            "outcome": outcome,
            "events": list(events),
        }
        attempted.append(result)
        for observed in events:
            if observed["line"] == target:
                for component in ("receiver", "argument"):
                    if observed[f"{component}_type"] == "NoneType":
                        found.setdefault(f"{target}-{component}", result)
        if len(found) == 4:
            break
    if len(found) == 4:
        break

payload = {
    "python_version": sys.version,
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "budget_seconds": budget,
    "elapsed_seconds": round(time.monotonic() - start, 3),
    "checked_late_patterns": checked,
    "late_bad_prefilter": late_bad,
    "early_safe_prefilter": early_safe,
    "early_rejection": dict(early_rejection),
    "attempted": attempted,
    "found": found,
    "limitations": [
        "Finite deterministic expressions with engineered Wild collisions; non-exhaustive.",
        "The original classify_sysode and original matcher execute directly, not the public dsolve entry point.",
        "The trace inspects the prospective update argument; a missing receiver raises before Python evaluates that argument.",
        "Prefilter matching can differ from classify_sysode's internally transformed equations; actual events decide reachability.",
    ],
}
path = HERE / "sympy-ode-later-branch-search.json"
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("Checked", checked, "late bad", late_bad, "early safe", early_safe, "found", sorted(found), "in",
      payload["elapsed_seconds"], "seconds:", path)
