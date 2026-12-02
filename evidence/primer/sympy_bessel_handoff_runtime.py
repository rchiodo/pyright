import importlib.util
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source_file = project / "sympy" / "solvers" / "ode" / "single.py"
test_file = project / "sympy" / "solvers" / "ode" / "tests" / "test_single.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Float, Function, Rational, S, Symbol, Wild, exp, factor, sin
from sympy.solvers.ode.single import SecondLinearBessel, SingleODEProblem


spec = importlib.util.spec_from_file_location("primer_sympy_bessel_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

case = None
branches = []
errors = []


def describe(value):
    return {"type": type(value).__name__, "repr": str(value)[:300]}


def trace_local(frame, event, result):
    if event == "line" and frame.f_lineno in (2754, 2757):
        locals_ = frame.f_locals
        coefficient = locals_["_coeff2"][locals_["b"]]
        item = {
            "case": case,
            "line": frame.f_lineno,
            "coefficient": describe(coefficient),
            "equals_zero": coefficient == 0,
        }
        if frame.f_lineno == 2757:
            match = factor(coefficient).match(locals_["d4"] ** 2)
            item["matched"] = match is not None
            item["contains_wildcard"] = match is not None and locals_["d4"] in match
            item["match"] = str(match)[:300]
        branches.append(item)
    elif event == "exception" and frame.f_lineno == 2757:
        exception_type, exception, _ = result
        errors.append({"case": case, "type": exception_type.__name__, "message": str(exception)})
    return trace_local


def trace_calls(frame, event, arg):
    if (
        event == "call"
        and frame.f_code.co_filename == str(source_file)
        and frame.f_code.co_firstlineno == 2693
    ):
        return trace_local
    return None


examples = tests._get_examples_ode_sol_2nd_linear_bessel
sys.settrace(trace_calls)
try:
    for name in ("2nd_lin_bessel_01", "2nd_lin_bessel_02", "2nd_lin_bessel_03"):
        case = name
        example = next(item for item in examples if item["example_name"] == name)
        result = tests._test_particular_example(example["hint"], example, solver_flag=True)
        assert result["msg"] == ""

    case = "original_symbolic_example_match"
    symbolic_example = next(item for item in examples if item["example_name"] == "2nd_lin_bessel_12")
    symbolic_solver = SecondLinearBessel(
        SingleODEProblem(symbolic_example["eq"], symbolic_example["func"], tests.x)
    )
    assert symbolic_solver.matches()

    x = Symbol("x")
    k = Symbol("k")
    fx = Function("g")(x)
    values = {
        "float_zero": Float(0),
        "fraction": Rational(1, 3),
        "negative": -2,
        "symbol": k,
        "symbol_sum": k + 1,
        "symbol_cube": k**3,
        "sine": sin(k),
        "exponential": exp(k),
    }
    generated = {}
    for name, coefficient in values.items():
        case = f"constructed_{name}"
        equation = x**2 * fx.diff(x, 2) + x * fx.diff(x) + (x**2 - coefficient) * fx
        solver = SecondLinearBessel(SingleODEProblem(equation, fx, x))
        try:
            matched = solver.matches()
        except Exception as error:
            generated[name] = {"error": f"{type(error).__name__}: {error}"}
        else:
            generated[name] = {"matched": matched}
finally:
    sys.settrace(None)

assert not errors, errors
assert any(item["case"] == "2nd_lin_bessel_01" and item["line"] == 2757 for item in branches)
assert any(item["case"] == "2nd_lin_bessel_03" and item["equals_zero"] for item in branches)
assert all(item.get("contains_wildcard", True) for item in branches)

d = Wild("d4", exclude=[x, fx, fx.diff(x)])
zero_float = Float(0)
assert zero_float != 0 and zero_float.is_zero
zero_match = factor(zero_float).match(d**2)
assert zero_match is None
try:
    zero_match[d]
except TypeError as error:
    direct_zero_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("A None match unexpectedly supported indexing")

output = state / "sympy-bessel-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_examples": [
                "2nd_lin_bessel_01",
                "2nd_lin_bessel_02",
                "2nd_lin_bessel_03",
            ],
            "original_symbolic_example_matched": True,
            "branches": branches,
            "errors": errors,
            "generated_odes": generated,
            "direct_float_zero_control": {
                "coefficient": describe(zero_float),
                "equals_integer_zero": zero_float == 0,
                "is_zero": bool(zero_float.is_zero),
                "match": str(zero_match),
                "error": direct_zero_error,
            },
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Recorded {len(branches)} Bessel coefficient-branch events")
print("Saved", output)
