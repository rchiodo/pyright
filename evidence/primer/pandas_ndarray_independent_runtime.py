import contextlib
import inspect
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

targets = (
    (root / "tests" / "frame" / "test_frame.py", "test_types_unique", 0),
    (root / "tests" / "series" / "test_series.py", "test_types_to_numpy", 6),
)
results = []
for filename, name, index in targets:
    test = runpy.run_path(str(filename))[name]
    original = test.__globals__["check"]
    calls = []

    def observe(value, *args, **kwargs):
        caller = inspect.currentframe().f_back
        if caller.f_code is test.__code__:
            calls.append({
                "line": caller.f_lineno, "type": type(value).__name__, "is_ndarray": isinstance(value, np.ndarray),
                "ndim": value.ndim if isinstance(value, np.ndarray) else None,
                "length": len(value) if isinstance(value, np.ndarray) else None,
                "dtype": str(value.dtype) if hasattr(value, "dtype") else None,
            })
        return original(value, *args, **kwargs)

    test()
    test.__globals__["check"] = observe
    try:
        test()
    finally:
        test.__globals__["check"] = original
    results.append({"test": name, "observation": calls[index], "total_check_calls": len(calls)})
assert results[0]["observation"]["line"] == 1736 and results[0]["observation"]["length"] == 2
assert results[1]["observation"]["line"] == 2159 and results[1]["observation"]["length"] == 0
assert all(item["observation"]["is_ndarray"] and item["observation"]["ndim"] == 1 for item in results)

cases = (
    ("integer", pd.Series([1, 2, 1])),
    ("float", pd.Series([1.5, 2.5])),
    ("bool", pd.Series([True, False])),
    ("timestamp", pd.Series([pd.Timestamp("2025-12-06"), pd.Timestamp("2025-12-07")])),
    ("timedelta", pd.Series([pd.Timedelta("1s"), pd.Timedelta("2s")])),
    ("timezone", pd.Series(pd.date_range("2025-12-06", periods=2, tz="UTC"))),
    ("period", pd.Series(pd.period_range("2025-12", periods=2, freq="M"))),
    ("categorical", pd.Series(["a", "b"], dtype="category")),
    ("nullable_integer", pd.Series([1, None], dtype="Int64")),
    ("nullable_string", pd.Series(["a", None], dtype="string")),
    ("object", pd.Series([object(), object()], dtype="object")),
    ("empty", pd.Series()),
)
namespace = runpy.run_path(str(other / "pandas_stubs_ndarray_witness.py"))
matrix = []
failures = {}
for name, series in cases:
    frame = pd.DataFrame({"col1": series})
    unique = frame["col1"].unique()
    array = frame["col1"].to_numpy()
    assert isinstance(array, np.ndarray) and array.ndim == 1
    assert namespace["unique_is_numpy"](frame) == isinstance(unique, np.ndarray)
    if name in ("timestamp", "timedelta", "categorical", "nullable_integer"):
        try:
            namespace["unique_as_bytes"](frame)
        except AttributeError as error:
            failures[name] = {"type": type(error).__name__, "message": str(error)}
        else:
            raise AssertionError(name)
    matrix.append({
        "case": name, "series_dtype": str(series.dtype), "unique_type": type(unique).__name__,
        "unique_is_ndarray": isinstance(unique, np.ndarray), "unique_has_tobytes": hasattr(unique, "tobytes"),
        "to_numpy_type": type(array).__name__, "to_numpy_ndim": array.ndim, "to_numpy_dtype": str(array.dtype),
    })
coordinator = json.loads((other / "pandas-stubs-ndarray-runtime.json").read_text(encoding="utf-8"))
assert matrix == coordinator["cases"]
assert [item["observation"] for item in results] == [
    item["observation"] for item in coordinator["original_tests"]
]
assert set(failures) == {"timestamp", "timedelta", "categorical", "nullable_integer"}
stdout, stderr = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
    runpy.run_path(str(here / "pandas_unique_minimal.py"), run_name="__main__")
assert "AttributeError" in stdout.getvalue()
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "original_tests_passed_with_real_and_recording_check": results, "cases": matrix,
    "unique_tobytes_failures": failures, "matrix_and_original_observations_match_coordinator": True,
    "minimal_stdout": stdout.getvalue(), "minimal_stderr": stderr.getvalue(),
    "fixture_note": "pyproject pins pandas 3.1.0; primer venv contains 3.1.1",
}
(here / "pandas-ndarray-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Both original tests, 12-dtype matrix, and unique runtime controls passed.")
