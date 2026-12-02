import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
witness_path = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834"
    r"\files\pandas_groupby_alias_witness.py"
)
spec = importlib.util.spec_from_file_location("pandas_groupby_alias_witness", witness_path)
assert spec and spec.loader
witness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(witness)

frame = pd.DataFrame({"a": ["x", "x", "y"], "values": [1, 2, 3]})
groupers = {
    "scalar": "a",
    "datetime": pd.DatetimeIndex(["2020-01-01", "2020-01-01", "2020-01-02"]),
    "timedelta": pd.TimedeltaIndex(["1 day", "1 day", "2 days"]),
    "period": pd.PeriodIndex(["2020-01", "2020-01", "2020-02"], freq="M"),
    "interval": pd.IntervalIndex.from_tuples([(0, 1), (0, 1), (1, 2)]),
    "multiindex": pd.MultiIndex.from_tuples([("x", 1), ("x", 1), ("y", 2)]),
    "series": pd.Series([1, 1, 2]),
}
functions = {
    "scalar": witness.scalar, "datetime": witness.datetime_index,
    "timedelta": witness.timedelta_index, "period": witness.period_index,
    "interval": witness.interval_index, "multiindex": witness.multi_index,
    "series": witness.series,
}
out = {
    "python": sys.version, "executable": sys.executable,
    "pandas": pd.__version__, "numpy": np.__version__,
    "witness": str(witness_path),
    "witness_sha256": hashlib.sha256(witness_path.read_bytes()).hexdigest(),
    "cases": {},
}
for name, grouper in groupers.items():
    actual = functions[name](frame) if name == "scalar" else functions[name](frame, grouper)
    assert isinstance(actual, pd.Series)
    try:
        witness.use_columns(actual)
    except AttributeError as exc:
        error = str(exc)
    else:
        raise AssertionError(f"{name}: Series unexpectedly has DataFrame.columns")
    default = frame.groupby(grouper).size()
    explicit_false = frame.groupby(grouper, as_index=False).size()
    assert isinstance(default, pd.Series) and isinstance(explicit_false, pd.DataFrame)
    out["cases"][name] = {
        "grouping_input_type": f"{type(grouper).__module__}.{type(grouper).__qualname__}",
        "callback_result": f"{type(actual).__module__}.{type(actual).__qualname__}",
        "downstream_exception": "AttributeError",
        "downstream_message": error,
        "default_result": f"{type(default).__module__}.{type(default).__qualname__}",
        "explicit_false_result": f"{type(explicit_false).__module__}.{type(explicit_false).__qualname__}",
    }
try:
    witness.bad_scalar_consumer()
except AttributeError as exc:
    out["minimal_overload_control"] = {"exception": type(exc).__name__, "message": str(exc)}
else:
    raise AssertionError("The incompatible scalar overload unexpectedly returned str")
assert out["cases"]["series"]["grouping_input_type"] == "pandas.Series"
(here / "pandas-groupby-independent-runtime.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Verified seven pandas callable witnesses, including Series[int], and explicit-False controls.")
