import json
import os
from pathlib import Path
import sys
import types


sys.dont_write_bytecode = True
state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "solvers" / "ode" / "lie_group.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Eq, Expr, Function, S, Symbol, cos, dsolve, sin
from sympy.solvers.ode.lie_group import _ode_lie_group_try_heuristic
from sympy.solvers.ode.subscheck import checkodesol


x, y = Symbol("x"), Symbol("y")
f, xi, eta = Function("f"), Function("xi"), Function("eta")
h = sin(x) ** 2 + cos(x) ** 2
equation = Eq(f(x).diff(x), h)
inf = [{xi(x, f(x)): S.One, eta(x, f(x)): S.One}]
events = {"direct_helper": [], "public_dsolve": []}
current = ""


def trace(frame, event, arg):
    if os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source)):
        return None
    if event == "line" and frame.f_lineno in (69, 88, 116, 119):
        local = frame.f_locals
        result = {"line": frame.f_lineno, "h": repr(local["h"])}
        if "rcoord" in local:
            for name in ("rcoord", "scoord"):
                value = local[name]
                result[name] = {
                    "type": f"{type(value).__module__}.{type(value).__qualname__}",
                    "repr": repr(value),
                    "is_expr": isinstance(value, Expr),
                }
        if "num" in local:
            result.update({"num": repr(local["num"]), "denom": repr(local["denom"])})
        events[current].append(result)
    return trace


current = "direct_helper"
sys.settrace(trace)
try:
    solution = _ode_lie_group_try_heuristic(
        equation, "user_defined", f(x), {"y": y, "h": h}, inf
    )
finally:
    sys.settrace(None)
assert len(solution) == 1
checked = checkodesol(equation, solution[0])
assert checked == (True, 0), (solution, checked)
alternate = [event for event in events[current] if event["line"] == 119]
assert len(alternate) == 1 and alternate[0]["rcoord"]["is_expr"]
assert alternate[0]["num"] == "1" and alternate[0]["denom"] == "0"

current = "public_dsolve"
sys.settrace(trace)
try:
    dsolve(equation, f(x), hint="lie_group", xi=1, eta=1)
except NotImplementedError as error:
    public_result = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("The public dsolve control unexpectedly succeeded")
finally:
    sys.settrace(None)
assert events[current] and all(event["line"] == 69 and event["h"] == "1" for event in events[current])

output = state / "sympy-lie-branch-runtime.json"
output.write_text(
    json.dumps(
        {
            "equation": repr(equation),
            "direct_helper_solution": repr(solution),
            "direct_helper_checkodesol": repr(checked),
            "public_dsolve": public_result,
            "events": events,
            "limitations": [
                "The direct private-helper call deliberately supplies an unsimplified h, bypassing normal dsolve preprocessing; it does not establish that public dsolve reaches line 119.",
                "The selected public dsolve call simplifies h to 1, never reaches line 119, and ends in NotImplementedError.",
                "The fixture lacks sympy._version; it is injected in memory.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Direct helper reached line 119 and passed checkodesol:", solution)
print("Public dsolve events:", len(events["public_dsolve"]), public_result)
print("Saved", output)
