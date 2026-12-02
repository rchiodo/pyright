import ast
import datetime
import hashlib
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
assert Path(sys.path[0]).resolve() == here
sys.path.pop(0)
import numpy as np
import pandas as pd

source = Path(r"Q:\src\primer-cmp\base\projects\spark\python\pyspark\pandas\tests\series\test_datetime.py")
tree = ast.parse(source.read_bytes(), filename=str(source))
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SeriesDateTimeTestsMixin")
fixture = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "pdf1")
fixture.decorator_list = []
module = ast.fix_missing_locations(ast.Module(body=[fixture], type_ignores=[]))
namespace = {"pd": pd, "np": np, "datetime": datetime}
exec(compile(module, str(source), "exec"), namespace)
pdf = namespace["pdf1"](None)
namespace["pdf"] = pdf
timestamp = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "test_timestamp_subtraction")
date_method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "test_date_subtraction")
assert any(isinstance(d, ast.Call) and ast.unparse(d.func) == "unittest.skip" for d in timestamp.decorator_list)
timestamp_expr = next(n.value for n in ast.walk(timestamp)
                      if isinstance(n, ast.Assign) and n.lineno == 66
                      and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "expected")
date_calls = [n for n in ast.walk(date_method)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr == "assert_eq" and len(n.args) == 2 and n.args[1].lineno in (133, 138, 143)]
assert {n.args[1].lineno for n in date_calls} == {133, 138, 143}
expressions = {66: timestamp_expr, **{n.args[1].lineno: n.args[1] for n in date_calls}}
observations = []
for line, node in sorted(expressions.items()):
    value = eval(compile(ast.Expression(node), str(source), "eval"), namespace)
    assert isinstance(value, pd.Series) and len(value) == 3
    assert all(isinstance(item, (int, np.integer)) for item in value)
    observations.append({
        "line": line, "expression": ast.unparse(node), "type": type(value).__name__,
        "dtype": str(value.dtype), "values": [int(v) for v in value],
    })

for name, action in (
    ("integer_floor_divide_timedelta", lambda: pd.Series([1, 2, 3]) // np.timedelta64(1, "s")),
    ("date_series_minus_integer", lambda: pdf["start_date"].dt.date - 1),
):
    try:
        action()
    except (TypeError, ValueError) as exc:
        observations.append({"control": name, "exception": type(exc).__name__, "message": str(exc)})
    else:
        raise AssertionError((name, "expected runtime failure"))

payload = {
    "source": str(source), "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "python": sys.version, "interpreter": sys.executable, "pandas": pd.__version__, "numpy": np.__version__,
    "observations": observations,
    "scope": (
        "Original pdf1 property and four original pandas-only expressions compiled from source AST. "
        "The timestamp test is skipped by unittest. No PySpark/JVM execution or original full tests ran. "
        "Runtime pandas 2.2.3/NumPy 1.26.4 differs from the primer venv, which lacks pandas."
    ),
}
(here / "spark-datetime-arithmetic-runtime.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
print("Executed four original pandas expressions and two invalid-operation controls.")
