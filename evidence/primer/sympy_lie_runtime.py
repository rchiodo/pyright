import json
import os
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "solvers" / "ode" / "lie_group.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Basic, Dummy, Eq, Expr, Function, Symbol, dsolve
from sympy.core.cache import clear_cache
from sympy.solvers.ode.lie_group import _lie_group_remove
from sympy.solvers.ode.tests.test_lie_group import test_user_infinitesimals
from sympy.solvers.ode.subscheck import checkodesol


def describe(value):
    cls = type(value)
    return {
        "type": f"{cls.__module__}.{cls.__qualname__}",
        "repr": repr(value),
        "is_expr": isinstance(value, Expr),
        "is_basic": isinstance(value, Basic),
    }


current = ""
events = []


def trace(frame, event, arg):
    if os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source)):
        return None
    if event == "line" and frame.f_lineno in (88, 116, 119):
        local = frame.f_locals
        events.append(
            {
                "case": current,
                "line": frame.f_lineno,
                "rcoord": describe(local["rcoord"]),
                "scoord": describe(local["scoord"]),
            }
        )
    return trace


tests = {}
current = "test_user_infinitesimals"
clear_cache()
print("Running original Lie-group test untraced", flush=True)
test_user_infinitesimals()
tests[current] = {"untraced": "passed"}
clear_cache()
print("Running original Lie-group test with targeted tracing", flush=True)
sys.settrace(trace)
try:
    test_user_infinitesimals()
finally:
    sys.settrace(None)
tests[current]["traced"] = "passed"

x = Symbol("x")
f = Function("f")
equations = {
    "constant": Eq(f(x).diff(x), 0),
    "linear": Eq(f(x).diff(x), f(x)),
    "quadratic": Eq(f(x).diff(x), x**2 * f(x)),
}
controls = {}
for current, equation in equations.items():
    print("Running", current, flush=True)
    clear_cache()
    sys.settrace(trace)
    try:
        solution = dsolve(equation, f(x), hint="lie_group")
    finally:
        sys.settrace(None)
    checked = checkodesol(equation, solution)
    assert checked[0] is True, (current, solution, checked)
    controls[current] = {"solution": repr(solution), "checkodesol": repr(checked)}

plain_basic = _lie_group_remove(Basic())
assert isinstance(plain_basic, Basic) and not isinstance(plain_basic, Expr)
failures = {}
for name, operation in (
    ("dummy_minus_basic", lambda: Dummy("r") - plain_basic),
    ("basic_minus_symbol", lambda: plain_basic - Symbol("C1")),
):
    try:
        operation()
    except TypeError as error:
        failures[name] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(f"{name} unexpectedly succeeded")
assert any(event["case"] == "test_user_infinitesimals" and event["line"] == 88 for event in events)
assert all(event["rcoord"]["is_expr"] and event["scoord"]["is_expr"] for event in events)

output = {
    "fixture": str(project),
    "version_injected_in_memory": True,
    "tests": tests,
    "controls": controls,
    "events": events,
    "generic_basic_control": {"value": describe(plain_basic), "failures": failures},
    "limitations": [
        "The original test and constructed equations do not establish all possible pdsolve RHS values or custom symbolic expressions.",
        "Basic() fails the subtractions in a direct _lie_group_remove control, but it has not been shown reaching these locations through a valid ODE.",
        "Any absent branch sites in the trace remain unwitnessed; no conclusion is drawn from source code alone.",
    ],
}
path = state / "sympy-lie-runtime.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("tests:", tests)
print("events by line:", {line: sum(event["line"] == line for event in events) for line in (88, 116, 119)})
print("controls:", controls)
print("saved:", path)
