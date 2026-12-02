import ast
import hashlib
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy


HERE = Path(__file__).resolve().parent
SOURCE = Path(
    r"Q:\src\primer-cmp\base\projects\spark\python\pyspark\pandas\tests\computation\test_corr.py"
)
tree = ast.parse(SOURCE.read_bytes(), filename=str(SOURCE))
method_node = next(
    node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "test_series_corr"
)
pdf_assignment = next(
    node
    for node in method_node.body
    if isinstance(node, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == "pdf" for target in node.targets)
)
loops = [
    node
    for node in method_node.body
    if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "method"
]
methods = [ast.literal_eval(node.iter) for node in loops]
assert methods == [["pearson", "spearman", "kendall"]] * 2
calls = [
    node
    for node in ast.walk(method_node)
    if isinstance(node, ast.Call) and node.lineno in (153, 184)
    and isinstance(node.func, ast.Attribute) and node.func.attr == "corr"
]
assert {node.lineno for node in calls} == {153, 184}
assert all(ast.unparse(node) == "(pser1 + 1).corr(pser2 - 2, method=method, min_periods=2)" for node in calls)
np.random.seed(0)
namespace = {"pd": pd, "np": np}
exec(compile(ast.Module(body=[pdf_assignment], type_ignores=[]), str(SOURCE), "exec"), namespace)
pdf = namespace["pdf"]
assert pdf.shape == (30, 4) and pdf.isna().all().all()
namespace.update(pser1=pdf.A, pser2=pdf.B)
original = []
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    for node in sorted(calls, key=lambda item: item.lineno):
        for method in methods[0]:
            namespace["method"] = method
            result = eval(compile(ast.Expression(node), str(SOURCE), "eval"), namespace)
            assert pd.isna(result)
            original.append({"line": node.lineno, "method": method, "is_nan": bool(pd.isna(result))})
runtime_warnings = [f"{type(item.message).__name__}: {item.message}" for item in caught]

nonempty = []
namespace.update(pser1=pd.Series([1.0, 3.0, 2.0, 4.0]), pser2=pd.Series([4.0, 2.0, 3.0, 1.0]))
for method in methods[0]:
    namespace["method"] = method
    result = eval(compile(ast.Expression(calls[0]), str(SOURCE), "eval"), namespace)
    assert np.isfinite(result)
    nonempty.append({"method": method, "value": float(result)})
namespace["method"] = "std"
try:
    eval(compile(ast.Expression(calls[0]), str(SOURCE), "eval"), namespace)
except ValueError as error:
    invalid = {"type": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("Invalid correlation method unexpectedly succeeded")

result = {
    "python": sys.version,
    "interpreter": sys.executable,
    "pandas": pd.__version__,
    "numpy": np.__version__,
    "scipy": scipy.__version__,
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "original_fixture": "Original AST-extracted DataFrame constructor with seeded random index and all-NaN float data",
    "methods": methods,
    "original_calls": original,
    "nonempty_controls": nonempty,
    "invalid_control": invalid,
    "runtime_warnings": runtime_warnings,
    "limitations": [
        "Only the original pandas reference expressions and DataFrame construction ran, not the Spark JVM or pytest.",
        "The runtime uses pandas 2.2.3/NumPy 2.5.5/SciPy 1.18.1, not the static primer's pandas-stubs environment.",
    ],
}
(HERE / "spark-corr-remaining-runtime.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Executed six original pandas correlation expressions and nonempty valid/invalid controls.")
