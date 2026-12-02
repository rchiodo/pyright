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

source = root / "tests" / "scalars" / "test_scalars.py"
namespace = runpy.run_path(str(source))
test = namespace["test_timedelta_add_sub"]
observations = []


def local_trace(frame, event, arg):
    if event == "line" and frame.f_lineno in (572, 613):
        left, right = frame.f_locals["as_dt_timedelta"], frame.f_locals["td"]
        value = left + right if frame.f_lineno == 572 else left - right
        observations.append({
            "line": frame.f_lineno, "left_type": type(left).__name__, "right_type": type(right).__name__,
            "result_type": type(value).__name__, "seconds": value.total_seconds(),
        })
    return local_trace


def global_trace(frame, event, arg):
    if event == "call" and frame.f_code is test.__code__:
        return local_trace
    return None


test()
sys.settrace(global_trace)
try:
    test()
finally:
    sys.settrace(None)
coordinator = json.loads((other / "pandas-stubs-reflected-runtime.json").read_text(encoding="utf-8"))
assert observations == coordinator["original_test"]["observations"]
left, right = dt.timedelta(days=1), pd.Timedelta("1 day")
assert type(left) is dt.timedelta and type(right) is pd.Timedelta and isinstance(right, dt.timedelta)
values = {
    "add_operator": left + right, "add_forward_direct": left.__add__(right),
    "add_reflected_direct": right.__radd__(left), "sub_operator": left - right,
    "sub_forward_direct": left.__sub__(right), "sub_reflected_direct": right.__rsub__(left),
}
results = {k: {"type": type(v).__name__, "seconds": v.total_seconds()} for k, v in values.items()}
assert results == coordinator["actual_vs_direct_calls"]
for op in ("add", "sub"):
    assert type(values[f"{op}_forward_direct"]) is dt.timedelta
    assert type(values[f"{op}_operator"]) is pd.Timedelta
    assert values[f"{op}_operator"] == values[f"{op}_reflected_direct"] == values[f"{op}_forward_direct"]


class InheritedTimedelta(dt.timedelta):
    pass


assert all(type(value) is dt.timedelta for value in (
    left + InheritedTimedelta(days=1), left - InheritedTimedelta(days=1),
    left + dt.timedelta(days=1), left - dt.timedelta(days=1),
))
result = {
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "pytz": pytz.__version__, "pytz_file": pytz.__file__,
    "original_test_passed_with_real_check_twice": observations, "actual_vs_direct_calls": results,
    "same_type_and_inherited_subclass_controls": "all returned datetime.timedelta",
    "all_runtime_observations_match_coordinator": True,
    "fixture_note": (
        "pyproject pins pandas 3.1.0; primer venv contains 3.1.1. "
        "The missing pytz dependency was installed in a separate session-local target."
    ),
}
(here / "pandas-reflected-independent-runtime.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Original reflected-operation test, direct calls and subclass controls reproduced.")
