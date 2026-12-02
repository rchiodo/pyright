"""Execute the checkout's actual mask helpers with their real NumPy/SciPy dependencies.

The SciPy venv is separate from the primer venv and does not change primer inputs.
Extracting the functions avoids importing scikit-learn's unbuilt extension modules.
"""
import ast
import sys
from contextlib import suppress
from math import isnan
from numbers import Real
from pathlib import Path

sys.path.remove(str(Path(__file__).parent))

import numpy as np
import scipy as scipy
from scipy import sparse as sp

root = Path(r"Q:\src\primer-cmp\base\projects\scikit-learn\sklearn\utils")
namespace = {
    "suppress": suppress,
    "isnan": isnan,
    "Real": Real,
    "np": np,
    "sp": sp,
    "get_config": lambda: {"sparse_interface": "spmatrix"},
}
for file, names in [
    ("_missing.py", {"is_scalar_nan"}),
    ("fixes.py", {"_object_dtype_isnan"}),
    ("_sparse.py", {"_align_api_if_sparse"}),
    ("_mask.py", {"_get_dense_mask", "_get_mask"}),
]:
    path = root / file
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in functions} == names
    target = dict(namespace) if file == "_sparse.py" else namespace
    if file == "_sparse.py":
        target["sp"] = scipy
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), target)
    if file == "_sparse.py":
        namespace["_align_api_if_sparse"] = target["_align_api_if_sparse"]

get_mask = namespace["_get_mask"]
for name, data, missing in [
    ("dense-nan", np.array([[1.0, np.nan], [2.0, 0.0]]), np.nan),
    ("dense-numeric", np.array([[1.0, np.nan], [2.0, 0.0]]), 2),
    ("dense-object", np.array([["a", None]], dtype=object), None),
    ("sparse-csc", sp.csc_matrix([[1.0, np.nan], [2.0, 0.0]]), np.nan),
]:
    result = get_mask(data, missing)
    assert not isinstance(result, (bool, np.bool_))
    print(name, type(result).__name__, "shape", result.shape)
    if sp.issparse(data):
        assert hasattr(result, "data")
        print("  .data", type(result.data).__name__)
    else:
        assert hasattr(result, "transpose") and hasattr(result, "copy")
        print("  .transpose", type(result.transpose()).__name__, ".copy", type(result.copy()).__name__)

print("numpy", np.__version__, "scipy", scipy.__version__)
