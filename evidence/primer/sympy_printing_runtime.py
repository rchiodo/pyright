import json
import os
from pathlib import Path
import sys
import types
import warnings


sys.dont_write_bytecode = True
state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "printing" / "str.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Basic, Expr, Mul, Pow, S, Symbol, simplify, sympify
from sympy.core.cache import clear_cache
from sympy.printing import ccode, julia_code, octave_code
from sympy.printing.tests import test_str


events = []
current = ""


def describe(value):
    return {
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
        "repr": repr(value),
        "is_expr": isinstance(value, Expr),
    }


def trace(frame, event, arg):
    if os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source)):
        return None
    if event == "line" and frame.f_lineno in (81, 352):
        local = frame.f_locals
        exponent = local["exp"] if frame.f_lineno == 81 else local["e"]
        power = local["item"] if frame.f_lineno == 81 else local["di"]
        events.append(
            {
                "case": current,
                "line": frame.f_lineno,
                "base": describe(power.base),
                "original_exponent": describe(power.exp),
                "new_exponent": describe(exponent),
                "symbolic": local.get("symbolic"),
            }
        )
    return trace


tests = {}
for name in (
    "test_Add",
    "test_Mul",
    "test_Pow",
    "test_sqrt",
    "test_issue_18788",
    "test_unevaluated_reciprocal_denominator",
):
    test = getattr(test_str, name)
    current = name
    print("Running", name, "untraced", flush=True)
    clear_cache()
    test()
    clear_cache()
    print("Running", name, "with targeted tracing", flush=True)
    sys.settrace(trace)
    try:
        test()
    finally:
        sys.settrace(None)
    tests[name] = {"untraced": "passed", "traced": "passed"}

x = Symbol("audit_x", positive=True)
y = Symbol("audit_y", real=True)
cases = {
    "normal_single_symbol": y * Pow(x, -y, evaluate=False),
    "normal_multiple_factors": y * Pow(x, -2 * y, evaluate=False),
    "normal_rational": y * Pow(x, -S.Half, evaluate=False),
    "unevaluated_symbol": Mul(S.One, Pow(x, -y, evaluate=False), evaluate=False),
    "unevaluated_integer": Mul(S.One, Pow(x, -2, evaluate=False), evaluate=False),
}
controls = {}
for current, expression in cases.items():
    clear_cache()
    sys.settrace(trace)
    try:
        rendered = str(expression)
    finally:
        sys.settrace(None)
    parsed = sympify(rendered, locals={"audit_x": x, "audit_y": y})
    assert simplify(parsed - expression) == 0, (current, rendered)
    controls[current] = {"rendered": rendered, "round_trip": "passed"}

code_printers = {}
for current, printer, expected in (
    ("ccode", ccode, "audit_y/sqrt(audit_x)"),
    ("julia_code", julia_code, "audit_y ./ sqrt(audit_x)"),
    ("octave_code", octave_code, "audit_y./sqrt(audit_x)"),
):
    clear_cache()
    sys.settrace(trace)
    try:
        rendered = printer(cases["normal_rational"])
    finally:
        sys.settrace(None)
    assert rendered == expected, (current, rendered)
    assert any(event["case"] == current and event["line"] == 81 for event in events)
    code_printers[current] = rendered

assert {event["line"] for event in events} == {81, 352}
assert all(
    event["base"]["is_expr"]
    and event["original_exponent"]["is_expr"]
    and event["new_exponent"]["is_expr"]
    for event in events
)
assert any(event["case"].startswith("test_") and event["line"] == 81 for event in events)
assert any(event["case"].startswith("test_") and event["line"] == 352 for event in events)

plain_basic = Basic()
singleton = Mul._from_args((plain_basic,))
assert singleton is plain_basic and not isinstance(singleton, Expr)
failures = {}
try:
    singleton - 1
except TypeError as error:
    failures["basic_minus_one"] = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Basic unexpectedly supports subtraction")
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    invalid_power = Pow(x, singleton, evaluate=False)
assert isinstance(invalid_power, Pow) and invalid_power.exp is singleton
assert any("non-Expr arguments in Pow is deprecated" in str(w.message) for w in caught)

output = state / "sympy-printing-runtime.json"
output.write_text(
    json.dumps(
        {
            "fixture": str(project),
            "tests": tests,
            "constructed_expressions": controls,
            "code_printers": code_printers,
            "events": events,
            "generic_non_expr_control": {
                "singleton": describe(singleton),
                "failures": failures,
                "power_constructed": True,
                "warnings": [str(w.message) for w in caught],
            },
            "limitations": [
                "The tests and constructed expressions do not establish every value that custom Expr subclasses or callers can provide to the printer.",
                "Mul._from_args returns a non-Expr Basic unchanged for a singleton. Pow accepts that deprecated, out-of-contract exponent with a warning; the control has not shown it reaching either reported subtraction or Pow call in the printer.",
                "The fixture lacks sympy._version; it is injected in memory.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Events by line:", {line: sum(event["line"] == line for event in events) for line in (81, 352)})
print("Constructed controls:", controls)
print("Saved", output)
