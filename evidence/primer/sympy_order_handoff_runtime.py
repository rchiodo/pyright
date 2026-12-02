import json
import os
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "series" / "order.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Basic, Order, Symbol, cos, exp, sin
from sympy.core.cache import clear_cache
from sympy.series.tests.test_order import test_eval, test_order_subs_limits


def describe(value):
    cls = type(value)
    return {
        "type": f"{cls.__module__}.{cls.__qualname__}",
        "repr": repr(value),
        "is_basic": isinstance(value, Basic),
    }


current = ""
events = []


def trace(frame, event, arg):
    if (
        event != "line"
        or os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source))
        or frame.f_code.co_name != "_eval_subs"
        or frame.f_lineno not in (494, 495, 496)
    ):
        return trace

    loc = frame.f_locals
    observation = {
        "case": current,
        "line": frame.f_lineno,
        "old": describe(loc["old"]),
        "new": describe(loc["new"]),
        "var": describe(loc["var"]),
        "d": describe(loc["d"]),
        "sol": describe(loc["sol"]),
    }
    if frame.f_lineno >= 495:
        mapping = loc["res"][0]
        observation["mapping"] = [
            {"key": describe(key), "value": describe(value), "key_is_dummy": key is loc["d"]}
            for key, value in mapping.items()
        ]
    if frame.f_lineno == 496:
        observation["point_after_limit"] = describe(loc["point"])
    events.append(observation)
    return trace


tests = {}
for name, test in (("test_eval", test_eval), ("test_order_subs_limits", test_order_subs_limits)):
    current = name
    clear_cache()
    test()
    tests[name] = {"untraced": "passed"}
    clear_cache()
    sys.settrace(trace)
    try:
        test()
    finally:
        sys.settrace(None)
    tests[name]["traced"] = "passed"

x, y = Symbol("x"), Symbol("y")
controls = {}
for current, replacement in (
    ("shift", y - 1),
    ("reciprocal", 1 / y),
    ("cosine", cos(y)),
    ("exponential", exp(y)),
    ("quadratic", y**2 + 1),
    ("implicit", sin(y) + y + 1),
):
    clear_cache()
    sys.settrace(trace)
    try:
        result = Order(x).subs(x, replacement)
        controls[current] = {"status": "returned", "result": describe(result)}
    except Exception as error:
        controls[current] = {
            "status": "raised",
            "exception": type(error).__name__,
            "message": str(error),
        }
    finally:
        sys.settrace(None)

assert controls["implicit"]["status"] == "raised"
assert controls["implicit"]["exception"] == "TypeError"
assert "ConditionSet" in controls["implicit"]["message"]
assert all(controls[name]["status"] == "returned" for name in controls if name != "implicit")
assert any(event["case"] == "test_eval" and event["line"] == 495 for event in events)
assert any(event["case"] == "test_order_subs_limits" and event["line"] == 495 for event in events)

artifact = {
    "fixture": str(project),
    "version_injected_in_memory": True,
    "tests": tests,
    "controls": controls,
    "events": events,
}
output = state / "sympy-order-runtime.json"
output.write_text(json.dumps(artifact, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("tests:", tests)
print("events:", len(events))
for case in (*tests, *controls):
    matches = [event for event in events if event["case"] == case and event["line"] == 494]
    print(case, "solves:", len(matches), "types:", sorted({event["sol"]["type"] for event in matches}))
print("implicit:", controls["implicit"])
