import importlib.util
import json
import operator
from pathlib import Path
import sys
import types
import warnings


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source_file = project / "sympy" / "diffgeom" / "diffgeom.py"
test_file = project / "sympy" / "diffgeom" / "tests" / "test_hyperbolic_space.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import (
    Add,
    Basic,
    Expr,
    ImmutableDenseNDimArray,
    ImmutableSparseNDimArray,
    Indexed,
    IndexedBase,
    S,
    Symbol,
    Tuple,
)
from sympy.diffgeom import (
    TensorProduct,
    metric_to_Christoffel_1st,
    metric_to_Christoffel_2nd,
    metric_to_Ricci_components,
    metric_to_Riemann_components,
)
from sympy.diffgeom.rn import R2


spec = importlib.util.spec_from_file_location("primer_sympy_hyperbolic_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

case = None
events = []


def describe(value):
    return {
        "type": type(value).__name__,
        "repr": str(value)[:300],
        "is_expr": isinstance(value, Expr),
        "is_indexed": isinstance(value, Indexed),
    }


def trace_local(frame, event, result):
    if event != "line":
        return trace_local
    local = frame.f_locals
    line = frame.f_lineno
    if line == 2133 and all(key in local for key in ("i", "j", "k", "l", "matrix", "ch_1st")):
        i, j, k, l = (local[name] for name in ("i", "j", "k", "l"))
        events.append(
            {
                "case": case,
                "line": line,
                "indices": [i, j, k, l],
                "matrix_entry": describe(local["matrix"][i, l]),
                "christoffel_entry": describe(local["ch_1st"][l, j, k]),
            }
        )
    elif line == 2181 and all(
        key in local for key in ("rho", "sig", "mu", "nu", "l", "ch_2nd")
    ):
        rho, sig, mu, nu, l = (local[name] for name in ("rho", "sig", "mu", "nu", "l"))
        ch = local["ch_2nd"]
        operands = (ch[rho, l, mu], ch[l, sig, nu], ch[rho, l, nu], ch[l, sig, mu])
        events.append(
            {
                "case": case,
                "line": line,
                "indices": [rho, sig, mu, nu, l],
                "operands": [describe(value) for value in operands],
                "products": [describe(operands[0] * operands[1]), describe(operands[2] * operands[3])],
            }
        )
    elif line == 2223 and all(key in local for key in ("i", "j", "k", "riemann")):
        i, j, k = (local[name] for name in ("i", "j", "k"))
        events.append(
            {
                "case": case,
                "line": line,
                "indices": [i, j, k],
                "riemann_entry": describe(local["riemann"][k, i, k, j]),
            }
        )
    return trace_local


def trace_calls(frame, event, arg):
    if (
        event == "call"
        and frame.f_code.co_filename == str(source_file)
        and frame.f_code.co_firstlineno in (2133, 2181, 2223)
    ):
        return trace_local
    return None


tests.test_H2()
case = "original_hyperbolic_test"
sys.settrace(trace_calls)
try:
    tests.test_H2()
    case = "constructed_indexed_metric"
    i = Symbol("primer_i", integer=True)
    indexed = IndexedBase("primer_A")[i]
    metric = TensorProduct(R2.dx, R2.dx) + (1 - 2 * indexed * R2.x) * TensorProduct(R2.dy, R2.dy)
    first = metric_to_Christoffel_1st(metric)
    second = metric_to_Christoffel_2nd(metric)
    riemann = metric_to_Riemann_components(metric)
    ricci = metric_to_Ricci_components(metric)
finally:
    sys.settrace(None)

assert first[0, 1, 1] == indexed and isinstance(first[0, 1, 1], Indexed)
assert second[0, 1, 1] == indexed and isinstance(second[0, 1, 1], Indexed)
for expected_case in ("original_hyperbolic_test", "constructed_indexed_metric"):
    assert {item["line"] for item in events if item["case"] == expected_case} == {2133, 2181, 2223}
    assert all(
        all(isinstance(index, int) for index in item["indices"])
        for item in events
        if item["case"] == expected_case
    )
assert any(
    item["line"] == 2133 and item["case"] == "constructed_indexed_metric"
    and item["christoffel_entry"]["is_indexed"]
    for item in events
)
assert any(
    item["line"] == 2181 and item["case"] == "constructed_indexed_metric"
    and any(value["is_indexed"] for value in item["operands"])
    for item in events
)

basic = Basic()
tuple_value = Tuple(1, 2)
dense = ImmutableDenseNDimArray([1, 2])
sparse = ImmutableSparseNDimArray([1, 2])
expr = Symbol("primer_expr")
array = ImmutableDenseNDimArray([indexed, basic])
assert array[0] == indexed and array[1] == basic


def run_control(function, *args):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            result = function(*args)
        except Exception as error:
            outcome = {"error": f"{type(error).__name__}: {error}"}
        else:
            try:
                outcome = {"result": describe(result)}
            except Exception as error:
                outcome = {
                    "result": {"type": type(result).__name__, "is_expr": isinstance(result, Expr)},
                    "display_error": f"{type(error).__name__}: {error}",
                }
        outcome["warnings"] = [
            {"type": type(item.message).__name__, "message": str(item.message).strip().splitlines()[0]}
            for item in caught
        ]
    return outcome


controls = {
    "indexed_times_basic": run_control(operator.mul, array[0], array[1]),
    "basic_times_indexed": run_control(operator.mul, array[1], array[0]),
    "tuple_minus_expr": run_control(operator.sub, tuple_value, expr),
    "expr_minus_tuple": run_control(operator.sub, expr, tuple_value),
    "expr_minus_dense": run_control(operator.sub, expr, dense),
    "expr_minus_sparse": run_control(operator.sub, expr, sparse),
    "add_indexed": run_control(Add, indexed, S.One),
    "add_basic": run_control(Add, basic, S.One),
    "add_tuple": run_control(Add, tuple_value, S.One),
    "add_dense": run_control(Add, dense, S.One),
    "add_sparse": run_control(Add, sparse, S.One),
}
assert all(controls[name]["error"].startswith("TypeError:") for name in (
    "indexed_times_basic", "basic_times_indexed", "tuple_minus_expr", "expr_minus_tuple",
    "expr_minus_dense", "expr_minus_sparse",
))
assert controls["add_indexed"]["result"]["is_expr"]
assert all(controls[name]["display_error"].startswith("AttributeError:") for name in (
    "add_basic", "add_tuple", "add_dense", "add_sparse",
))

probe_array = ImmutableDenseNDimArray([[1, 2], [3, 4]])
index_controls = {
    "integer": describe(probe_array[0, 0]),
    "symbolic": describe(probe_array[i, 0]),
    "slice": describe(probe_array[0, :]),
    "integer_indexed_value": describe(array[0]),
    "integer_basic_value": describe(array[1]),
}
assert index_controls["symbolic"]["is_indexed"]
assert index_controls["slice"]["type"] == "ImmutableDenseNDimArray"
assert index_controls["integer_indexed_value"]["is_indexed"]
assert not index_controls["integer_basic_value"]["is_expr"]

output = state / "sympy-diffgeom-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_test": "sympy.diffgeom.tests.test_hyperbolic_space.test_H2",
            "traced_original_test_also_passed": True,
            "constructed_metric": str(metric),
            "constructed_first_entry": describe(first[0, 1, 1]),
            "constructed_second_entry": describe(second[0, 1, 1]),
            "constructed_riemann_shape": [int(size) for size in riemann.shape],
            "constructed_ricci_shape": [int(size) for size in ricci.shape],
            "events": events,
            "index_controls": index_controls,
            "operation_controls": controls,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Recorded {len(events)} differential-geometry events")
print("Saved", output)
