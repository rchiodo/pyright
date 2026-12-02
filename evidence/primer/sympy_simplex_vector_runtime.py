import importlib.util
import json
import sys
import types
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
sys.path = [p for p in sys.path if Path(p).resolve() != here]
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
sys.path.insert(0, str(root))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import sympy
from sympy import Expr, Integer, Matrix, S, Symbol
from sympy.core.add import Add
from sympy.core.mul import Mul
from sympy.matrices.matrixbase import MatrixBase
from sympy.solvers.simplex import _abcd, _m, _primal_dual
from sympy.vector import CoordSys3D
from sympy.vector.vector import VectorAdd, VectorMul


path = root / r"sympy\solvers\tests\test_simplex.py"
spec = importlib.util.spec_from_file_location("primer_simplex_tests", path)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)
tests.test_simplex()
tests.test_lpmin_lpmax()

hits = Counter()
observed = {}
simplex_path = str(root / r"sympy\solvers\simplex.py").lower()
test_path = str(path).lower()


def trace(frame, event, arg):
    if event != "line":
        return trace
    source = frame.f_code.co_filename.lower()
    line = frame.f_lineno
    if source == simplex_path and frame.f_code.co_name == "_primal_dual" and line in (545, 546, 547):
        hits[f"simplex:{line}"] += 1
        for name in ("A", "b", "c"):
            assert isinstance(frame.f_locals[name], MatrixBase)
        observed[f"simplex:{line}"] = {name: type(frame.f_locals[name]).__name__ for name in ("A", "b", "c")}
    if source == test_path and frame.f_code.co_name == "test_simplex" and line in (137, 138):
        hits[f"test:{line}"] += 1
        for name in ("C", "D"):
            assert isinstance(frame.f_locals[name], MatrixBase)
        observed[f"test:{line}"] = {name: type(frame.f_locals[name]).__name__ for name in ("C", "D")}
    return trace


sys.settrace(trace)
try:
    tests.test_simplex()
    tests.test_lpmin_lpmax()
finally:
    sys.settrace(None)
assert all(hits[name] for name in ("simplex:545", "simplex:546", "simplex:547", "test:137", "test:138"))

data = [[[1, 1], [-1, 1], [0, 1], [-1, 0]], [5, 1, 2, -1], [[1, 1]], [-1]]
matrix = _m(*data)
matrix_parts = _abcd(matrix, list=False)
list_parts = _abcd(matrix, list=True)
assert all(isinstance(part, MatrixBase) for part in matrix_parts)
assert all(isinstance(part, list) for part in list_parts)
assert any(isinstance(part[0], list) for part in list_parts)
assert any(part and not isinstance(part[0], list) for part in list_parts)
assert all(isinstance(item, Expr) for part in list_parts for row in part
           for item in (row if isinstance(row, list) else [row]))

invalid = {}
for name, action in {
    "negate_list": lambda: -list_parts[2],
    "multiply_list_matrix": lambda: list_parts[2] * Matrix([1, 2]),
    "wrong_number_of_lists": lambda: _primal_dual([[1], [2]]),
}.items():
    try:
        action()
    except (TypeError, ValueError) as error:
        invalid[name] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(name)

coordinate = CoordSys3D("Control")
add = coordinate.i + coordinate.j
mul = 3 * coordinate.i
assert isinstance(add, VectorAdd) and isinstance(mul, VectorMul)
assert next(cls for cls in type(add).__mro__ if "_eval_power" in cls.__dict__) is Add
assert next(cls for cls in type(mul).__mro__ if "_eval_power" in cls.__dict__) is Mul
power = {}
for name, obj in (("VectorAdd", add), ("VectorMul", mul)):
    power[name] = {}
    for exponent in (S(2), S.Half, Symbol("p")):
        try:
            value = obj._eval_power(exponent)
        except TypeError as error:
            power[name][str(exponent)] = f"{type(error).__name__}: {error}"
        else:
            assert isinstance(value, Expr) or value is None
            power[name][str(exponent)] = type(value).__name__

probe_path = here / "sympy_simplex_vector_probe.py"
probe_spec = importlib.util.spec_from_file_location("primer_simplex_vector_probe", probe_path)
assert probe_spec is not None and probe_spec.loader is not None
probe = importlib.util.module_from_spec(probe_spec)
probe_spec.loader.exec_module(probe)
assert isinstance(coordinate.i.separate(), dict)
try:
    probe.actual_vector(coordinate.i)
except AttributeError as error:
    separate_failure = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Vector.separate returned a dict with unexpected evalf")

result = {
    "python": sys.version, "sympy": sympy.__version__,
    "original_tests_passed_twice": ["test_simplex", "test_lpmin_lpmax"],
    "line_hits": dict(hits), "observed": observed,
    "matrix_parts": [type(part).__name__ for part in matrix_parts],
    "list_parts": [str(part) for part in list_parts],
    "invalid_controls": invalid, "vector_power_controls": power,
    "vector_separate_failure": separate_failure,
    "limitations": [
        "A generated sympy._version module is injected in memory.",
        "The vector _eval_power controls cover ordinary constructed vectors, not arbitrary subclasses.",
        "The no-list _abcd claim is for matrix inputs and list=False; list=True deliberately differs.",
    ],
}
(here / "sympy-simplex-vector-runtime.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Original simplex tests passed twice; matrix/list and vector controls completed.")
