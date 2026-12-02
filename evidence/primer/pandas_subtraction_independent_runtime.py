import inspect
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
import numpy as np
import pandas as pd

source = root / "tests" / "series" / "test_sub.py"
namespace = runpy.run_path(str(source))
test = namespace["test_sub_ts_numpy_datetime"]
timestamps = namespace["left_ts"].__wrapped__()
timedeltas = namespace["left_td"].__wrapped__()
anchor = np.datetime64(namespace["anchor"])
original_check = test.__globals__["check"]
calls = []


def observe(value, *args, **kwargs):
    frame = inspect.currentframe()
    assert frame is not None and frame.f_back is not None
    caller = frame.f_back
    if caller.f_code is test.__code__ and caller.f_lineno == 263:
        calls.append({
            "line": caller.f_lineno, "type": type(value).__name__, "dtype": str(value.dtype),
            "length": len(value), "first_type": type(value.iloc[0]).__name__,
            "first_seconds": float(value.iloc[0].total_seconds()),
        })
    return original_check(value, *args, **kwargs)


test(timestamps, timedeltas)
test.__globals__["check"] = observe
try:
    test(timestamps, timedeltas)
finally:
    test.__globals__["check"] = original_check
assert len(calls) == 1
coordinator = json.loads((other / "pandas-stubs-subtraction-runtime.json").read_text(encoding="utf-8"))
assert calls[0] == coordinator["original_test"]["observation"]
successes = []
for name, series in (
    ("timestamp", timestamps),
    ("timestamp_with_nat", pd.Series([pd.Timestamp("2025-08-19"), pd.NaT])),
):
    result = series - anchor
    assert isinstance(result, pd.Series) and isinstance(result.iloc[0], pd.Timedelta)
    successes.append({"case": name, "dtype": str(result.dtype), "first_type": type(result.iloc[0]).__name__})
failures = []
for name, series in (
    ("integer", pd.Series([1, 2, 3])),
    ("timedelta", timedeltas),
    ("timezone_aware", pd.Series(pd.date_range("2025-08-19", periods=3, tz="UTC"))),
    ("object_datetime", pd.Series([pd.Timestamp("2025-08-19"), pd.Timestamp("2025-08-20")], dtype=object)),
):
    try:
        series - anchor
    except (TypeError, ValueError) as exc:
        failures.append({"case": name, "exception": type(exc).__name__, "message": str(exc)})
    else:
        raise AssertionError((name, "expected incompatible subtraction"))
assert successes == coordinator["successful_controls"]
assert failures == coordinator["failing_controls"]
probe = runpy.run_path(str(other / "pandas_stubs_subtraction_witness.py"))
subclasses = []
for name in ("UntypedResultSeries", "TypedResultSeries"):
    result = probe["consume_series"](probe[name]([pd.Timestamp("2025-08-19")]), anchor)
    assert isinstance(result, pd.Series) and int(result.iloc[0]) == 42
    subclasses.append({"class": name, "dtype": str(result.dtype), "first_type": type(result.iloc[0]).__name__})
assert subclasses == coordinator["constructed_subclass_controls"]
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "original_test_passed_with_real_fixtures_and_check_twice": calls[0],
    "successful_controls": successes, "failing_controls": failures, "subclass_controls": subclasses,
    "all_runtime_observations_match_coordinator": True,
    "fixture_note": "pyproject pins pandas 3.1.0; primer venv contains 3.1.1",
}
(here / "pandas-subtraction-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Original subtraction test and eight valid, invalid and subclass controls reproduced.")
