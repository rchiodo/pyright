import inspect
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

files = (root / "tests" / "indexes" / "test_truediv.py", root / "tests" / "series" / "test_truediv.py")
results = []
for filename, expected_line in zip(files, (61, 149)):
    namespace = runpy.run_path(str(filename))
    fixture = namespace["left_i"].__wrapped__()
    test = namespace["test_truediv_numpy_array"]
    original = test.__globals__["check"]
    calls = []

    def observe(value, *args, **kwargs):
        caller = inspect.currentframe().f_back
        if caller.f_code is test.__code__ and caller.f_lineno == expected_line:
            calls.append({
                "line": caller.f_lineno, "type": type(value).__name__, "dtype": str(value.dtype),
                "is_index": isinstance(value, pd.Index), "is_series": isinstance(value, pd.Series),
                "length": len(value), "middle_is_positive_infinity": bool(np.isposinf(value[1])),
            })
        return original(value, *args, **kwargs)

    with np.errstate(divide="ignore", invalid="ignore"):
        test(fixture)
        test.__globals__["check"] = observe
        try:
            test(fixture)
        finally:
            test.__globals__["check"] = original
    assert len(calls) == 1
    results.append({"file": str(filename), "observation": calls[0]})
divisor = np.array([True, False, True], dtype=np.bool_)
data = (
    ("integer", [1, 2, 3]), ("float", [1.0, 2.0, 3.0]), ("complex", [1j, 2j, 3j]),
    ("bool", [True, False, True]), ("timedelta", pd.to_timedelta([1, 2, 3], unit="s")),
)
matrix = []
for cls in (pd.Index, pd.Series):
    for name, values in data:
        try:
            with np.errstate(divide="ignore", invalid="ignore"):
                result = cls(values) / divisor
        except (NotImplementedError, TypeError) as error:
            assert (name == "bool" and isinstance(error, NotImplementedError)) or (
                name == "timedelta" and isinstance(error, TypeError)
            )
            matrix.append({"container": cls.__name__, "case": name, "exception": type(error).__name__,
                           "message": str(error)})
        else:
            assert name in ("integer", "float", "complex") and isinstance(result, cls) and len(result) == 3
            matrix.append({"container": cls.__name__, "case": name, "result_type": type(result).__name__,
                           "result_dtype": str(result.dtype), "matches_container": True, "length": len(result)})
coordinator = json.loads((other / "pandas-stubs-division-runtime.json").read_text(encoding="utf-8"))
assert matrix == coordinator["cases"]
assert [item["observation"] for item in results] == [
    item["observation"] for item in coordinator["original_tests"]
]
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "both_original_tests_passed_with_real_fixture_and_check": results, "cases": matrix,
    "matrix_and_original_observations_match_coordinator": True,
    "fixture_note": "pyproject pins pandas 3.1.0; primer venv contains 3.1.1",
}
(here / "pandas-division-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Both original division tests and ten numeric/invalid controls reproduced.")
