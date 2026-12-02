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

filename = root / "tests" / "series" / "test_series.py"
test = runpy.run_path(str(filename))["test_types_quantile"]
original = test.__globals__["check"]
calls = []


def observe(value, *args, **kwargs):
    caller = inspect.currentframe().f_back
    if caller.f_code is test.__code__:
        calls.append({
            "line": caller.f_lineno, "type": type(value).__name__, "value": str(value),
            "is_floating": isinstance(value, np.floating), "is_integer": isinstance(value, np.integer),
        })
    return original(value, *args, **kwargs)


test()
test.__globals__["check"] = observe
try:
    test()
finally:
    test.__globals__["check"] = original
assert len(calls) == 15 and 692 <= calls[-1]["line"] <= 695 and calls[-1]["is_floating"]
cases = (("integer", pd.Series([1, 2, 3, 10])), ("float", pd.Series([1.0, 2, 3, 10])))
witness = runpy.run_path(str(other / "pandas_stubs_quantile_witness.py"))
matrix = []
for name, series in cases:
    frame = pd.DataFrame({0: series})
    for interpolation in ("nearest", "lower", "higher", "linear", "midpoint"):
        value = frame[0].quantile(interpolation=interpolation)
        integer = isinstance(value, np.integer)
        floating = isinstance(value, np.floating)
        assert integer != floating
        assert integer == (name == "integer" and interpolation in ("nearest", "lower", "higher"))
        matrix.append({
            "series": name, "interpolation": interpolation, "result_type": type(value).__name__,
            "value": str(value), "is_integer": integer, "is_floating": floating,
        })
    assert witness["quantile_is_float"](frame) == (name == "float")
assert witness["quantile_ratio"](pd.DataFrame({0: cases[1][1]})) == (3, 1)
try:
    witness["quantile_ratio"](pd.DataFrame({0: cases[0][1]}))
except AttributeError as error:
    failure = {"exception": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("integer quantile unexpectedly has as_integer_ratio")
coordinator = json.loads((other / "pandas-stubs-quantile-runtime.json").read_text(encoding="utf-8"))
assert matrix == coordinator["cases"]
assert calls[-1] == coordinator["original_test"]["observation"]
assert failure == coordinator["integer_ratio_failure"]
stdout, stderr = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
    runpy.run_path(str(here / "pandas_quantile_minimal.py"), run_name="__main__")
assert "AttributeError" in stdout.getvalue()
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "original_test_passed_with_real_and_recording_check": True, "original_observation": calls[-1],
    "check_calls": len(calls), "cases": matrix, "integer_ratio_failure": failure,
    "matrix_original_and_failure_match_coordinator": True,
    "minimal_stdout": stdout.getvalue(), "minimal_stderr": stderr.getvalue(),
    "fixture_note": "pyproject pins pandas 3.1.0; primer venv contains 3.1.1",
}
(here / "pandas-quantile-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Original quantile test, ten dtype/interpolation controls, and runtime failure reproduced.")
