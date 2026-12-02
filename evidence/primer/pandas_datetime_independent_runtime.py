import contextlib
import io
import json
import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
assert Path(sys.path[0]).resolve() == here
sys.path.pop(0)
root = Path(r"Q:\src\primer-cmp\base\projects\pandas-stubs")
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
assert Path.cwd().resolve() == root.resolve()
sys.path.insert(0, str(root))
import numpy as np
import pandas as pd
from pandas import DataFrame, Timedelta, Timestamp
from pandas.core.indexes.accessors import CombinedDatetimelikeProperties

fixture = root / "tests" / "series" / "test_properties.py"
test = runpy.run_path(str(fixture))["test_property_dt"]
observations = []


def local_trace(frame, event, arg):
    if event == "line" and frame.f_lineno in (61, 65, 70, 75):
        column = frame.f_locals["df"]["ts" if frame.f_lineno in (61, 70) else "td"]
        accessor = column.dt
        item = {
            "line": frame.f_lineno, "column_dtype": str(column.dtype),
            "accessor_type": type(accessor).__name__,
            "is_combined_instance": isinstance(accessor, CombinedDatetimelikeProperties),
        }
        if frame.f_lineno == 70:
            year = accessor.year
            item.update({"value": int(year.iloc[0]), "dtype": str(year.dtype),
                         "value_type": type(year.iloc[0]).__name__})
        if frame.f_lineno == 75:
            seconds = accessor.total_seconds()
            item.update({"value": float(seconds.iloc[0]), "dtype": str(seconds.dtype),
                         "value_type": type(seconds.iloc[0]).__name__})
        observations.append(item)
    return local_trace


def global_trace(frame, event, arg):
    return local_trace if event == "call" and frame.f_code is test.__code__ else None


test()
sys.settrace(global_trace)
try:
    test()
finally:
    sys.settrace(None)
coordinator = json.loads((other / "pandas-stubs-datetime-runtime.json").read_text(encoding="utf-8"))
assert observations == coordinator["target_observations"]
namespace = runpy.run_path(str(other / "pandas_stubs_datetime_witness.py"))
frame = DataFrame({"ts": [Timestamp(2025, 12, 6)], "td": [Timedelta(1, "s")]})
returned = {name: namespace[name](frame) for name in ("timestamp_branch", "timedelta_branch", "consumers")}
assert returned == {"timestamp_branch": 42, "timedelta_branch": 42, "consumers": (2025, 1.0)}
failures = {}
for name in ("invalid_year_assertion", "invalid_seconds_assertion"):
    try:
        namespace[name](frame)
    except AttributeError as error:
        failures[name] = {"type": type(error).__name__, "message": str(error)}
    else:
        raise AssertionError(name)
stdout, stderr = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
    runpy.run_path(str(here / "pandas_datetime_minimal.py"), run_name="__main__")
assert "valid 2025" in stdout.getvalue() and "AttributeError" in stdout.getvalue()
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "fixture": str(root), "original_test_passed_traced_and_untraced": True,
    "target_observations": observations, "target_observations_match_coordinator": True,
    "witness_returns": returned, "invalid_witness_failures": failures,
    "minimal_stdout": stdout.getvalue(), "minimal_stderr": stderr.getvalue(),
    "fixture_dependency_note": coordinator["fixture_dependency_note"],
}
(here / "pandas-datetime-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Pandas original test, typed consumers, invalid controls and minimal runtime witness passed.")
