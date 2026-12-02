import json
import os
from pathlib import Path
import sys
import types


sys.dont_write_bytecode = True
state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "utilities" / "tests" / "test_wester.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import S, Symbol, fourier_series, pi, sin
from sympy.core.cache import clear_cache
from sympy.series.fourier import FourierSeries
from sympy.series.tests.test_fourier import test_FourierSeries
from sympy.utilities.tests.test_wester import test_X21


def describe(value):
    return {
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
        "repr": repr(value),
    }


events = []


def trace(frame, event, arg):
    if os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source)):
        return None
    if event == "line" and frame.f_lineno in (2856, 2859, 2860):
        series = frame.f_locals["s"]
        events.append(
            {
                "line": frame.f_lineno,
                "series_type": f"{type(series).__module__}.{type(series).__qualname__}",
                "is_fourier_series": isinstance(series, FourierSeries),
                "an": describe(series.an),
                "bn": describe(series.bn),
                "an_formula": repr(series.an.formula),
                "bn_formula": repr(series.bn.formula),
                "bn_variables": [repr(value) for value in series.bn.variables],
            }
        )
    return trace


print("Running original Wester test untraced", flush=True)
clear_cache()
test_X21()
print("Running original Wester test with targeted tracing", flush=True)
clear_cache()
sys.settrace(trace)
try:
    test_X21()
finally:
    sys.settrace(None)
assert {event["line"] for event in events} == {2856, 2859, 2860}
assert all(event["is_fourier_series"] for event in events)
assert all(event["an_formula"] == "0" for event in events)

print("Running original Fourier-series test", flush=True)
clear_cache()
test_FourierSeries()

x = Symbol("audit_x")
other = Symbol("audit_other")
controls = {}
for name, value in (("zero", S.Zero), ("one", S.One), ("other_symbol", other)):
    result = fourier_series(value, (x, -pi, pi))
    errors = {}
    for attribute in ("an", "bn"):
        try:
            getattr(result, attribute)
        except AttributeError as error:
            errors[attribute] = f"{type(error).__name__}: {error}"
        else:
            raise AssertionError(f"{name} unexpectedly has {attribute}")
    assert result == value
    controls[name] = {"result": describe(result), "errors": errors}

finite = fourier_series(sin(x), (x, -pi, pi))
assert isinstance(finite, FourierSeries)
finite_errors = {}
for attribute in ("an", "bn"):
    try:
        getattr(getattr(finite, attribute), "formula")
    except AttributeError as error:
        finite_errors[attribute] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(f"Finite sine unexpectedly has {attribute}.formula")
controls["finite_sine"] = {
    "result_type": f"{type(finite).__module__}.{type(finite).__qualname__}",
    "an": describe(finite.an),
    "bn": describe(finite.bn),
    "an_has_formula": hasattr(finite.an, "formula"),
    "bn_has_formula": hasattr(finite.bn, "formula"),
    "formula_errors": finite_errors,
}
output = state / "sympy-wester-runtime.json"
output.write_text(
    json.dumps(
        {
            "fixture": str(project),
            "tests": {
                "test_X21": {"untraced": "passed", "traced": "passed"},
                "test_FourierSeries": {"untraced": "passed"},
            },
            "events": events,
            "controls": controls,
            "limitations": [
                "Constant-input controls exercise the same API with different inputs; they do not occur in the fixed Wester test.",
                "The full Pyright return inference and its effect on constant-input consumers require a separate static replay.",
                "The fixture lacks sympy._version; it is injected in memory.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Wester events:", [event["line"] for event in events])
print("Constant controls:", {name: data["result"] for name, data in controls.items() if name != "finite_sine"})
print("Finite sine:", controls["finite_sine"])
print("Saved", output)
