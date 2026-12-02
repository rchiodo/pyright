import datetime as dt
import json
import runpy
import sys
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\pandas-stubs")
assert Path.cwd().resolve() == root.resolve()
assert Path(sys.path[0]).resolve() == here
sys.path.pop(0)
sys.path.insert(0, str(root))
sys.path.insert(0, str(other / "pandas-reflected-deps"))
import numpy as np
import pandas as pd
import pytz


source = root / "tests" / "test_timefuncs.py"
namespace = runpy.run_path(str(source))
test = namespace["test_timedelta64_and_arithmatic_operator"]
observations = []


def trace(frame, event, arg):
    if event == "line" and frame.f_code is test.__code__ and frame.f_lineno == 1759:
        value = frame.f_locals["s4"] - frame.f_locals["td1"]
        observations.append({
            "line": frame.f_lineno,
            "source_dtype": str(frame.f_locals["s4"].dtype),
            "source_first_type": type(frame.f_locals["s4"].iloc[0]).__name__,
            "result_dtype": str(value.dtype), "result_first_type": type(value.iloc[0]).__name__,
            "result_first_value": str(value.iloc[0]), "length": len(value),
        })
    return trace


test()
sys.settrace(trace)
try:
    test()
finally:
    sys.settrace(None)
coordinator = json.loads((other / "pandas-stubs-object-subtraction-runtime.json").read_text(encoding="utf-8"))
assert observations == coordinator["original_test"]["observations"]
delta = pd.Timedelta(1, "D")
inputs = {
    "timestamp": pd.Series(pd.date_range("2020-01-01", periods=2)),
    "timedelta": pd.Series(pd.timedelta_range("1 day", periods=2)),
    "python_date": pd.Series([dt.date(2020, 1, 1), dt.date(2020, 1, 2)]),
    "integer": pd.Series([1, 2]),
}
controls = []
for name, series in inputs.items():
    obj = series.astype(object)
    try:
        value = obj - delta
    except (TypeError, ValueError) as exc:
        controls.append({
            "case": name, "input_dtype": str(obj.dtype),
            "exception": type(exc).__name__, "message": str(exc),
        })
    else:
        controls.append({
            "case": name, "input_dtype": str(obj.dtype), "input_first_type": type(obj.iloc[0]).__name__,
            "result_dtype": str(value.dtype), "result_first_type": type(value.iloc[0]).__name__,
            "result_first_value": str(value.iloc[0]),
        })
assert controls == coordinator["object_subtraction_controls"]
witness = runpy.run_path(str(other / "pandas_stubs_object_subtraction_probe.py"))
witness["first_is_timedelta"].__globals__["reveal_type"] = lambda value: value
constructed = witness["constructed_timedelta_case"]()
assert isinstance(constructed.iloc[0], pd.Timedelta)
assert not witness["first_is_timedelta"](inputs["timestamp"], delta)
assert witness["first_is_timedelta"](inputs["timedelta"], delta)
assert witness["timestamp_year"](inputs["timestamp"], delta) == 2019
try:
    witness["timestamp_year"](inputs["timedelta"], delta)
except AttributeError as exc:
    failure = {"exception": type(exc).__name__, "message": str(exc)}
else:
    raise AssertionError("The timestamp-only consumer unexpectedly succeeded on Timedelta")
assert failure == coordinator["constructed_timedelta_year_failure"]
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "pytz": pytz.__version__, "original_test_passed_twice": observations,
    "controls": controls, "constructed_consumer_failure": failure,
    "all_runtime_observations_match_coordinator": True,
    "fixture_note": "pyproject pins pandas 3.1.0; primer venv contains 3.1.1",
}
(here / "pandas-object-subtraction-independent-runtime.json").write_text(
    json.dumps(result, indent=2), encoding="utf-8"
)
print("Original test and timestamp, timedelta, date, integer and consumer controls reproduced.")
