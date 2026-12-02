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

from sympy import Add, Float, Integral, Mul, Pow, S, Symbol, Wild, cos, factor, pi, sin, sinh
from sympy.solvers.ode.single import SecondLinearBessel, SingleODEProblem


spec = importlib.util.spec_from_file_location("primer_sympy_bessel_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

case = None
events = []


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
        events.append(item)
    if event == "exception" and frame.f_lineno == 2757:
        exception_type, exception, _ = result
        events.append(
            {"case": case, "line": frame.f_lineno, "exception": f"{exception_type.__name__}: {exception}"}
        )
    return trace_local


def trace_calls(frame, event, arg):
    if event == "call" and frame.f_code.co_filename == str(source_file) and frame.f_code.co_firstlineno == 2693:
        return trace_local
    return None


x = tests.x
f = tests.f(x)
k = Symbol("primer_bessel_k")
d = Wild("d4", exclude=[x, f, f.diff(x)])
zero_cases = {
    "float_zero": Float(0),
    "unevaluated_sine": sin(pi, evaluate=False),
    "unevaluated_cosine": cos(pi / 2, evaluate=False),
    "unevaluated_hyperbolic_sine": sinh(S.Zero, evaluate=False),
    "unevaluated_sum": Add(k, -k, evaluate=False),
    "unevaluated_product": Mul(S.Zero, k, evaluate=False),
    "unevaluated_power": Pow(Float(0), S.One, evaluate=False),
    "zero_integral": Integral(S.Zero, (k, 0, 1)),
}
original = {}
constructed = {}
sys.settrace(trace_calls)
try:
    for example in tests._get_examples_ode_sol_2nd_linear_bessel:
        case = example["example_name"]
        solver = SecondLinearBessel(SingleODEProblem(example["eq"], example["func"], x))
        try:
            original[case] = {"matched": solver.matches()}
        except Exception as error:
            original[case] = {"error": f"{type(error).__name__}: {error}"}
        print(case, original[case], flush=True)

    for name, value in zero_cases.items():
        case = f"zero_{name}"
        record = {"value": describe(value), "equals_zero": value == 0, "is_zero": value.is_zero}
        try:
            normalized = factor(value)
            result = normalized.match(d**2)
            record["factor"] = describe(normalized)
            record["direct_match"] = None if result is None else str(result)
        except Exception as error:
            record["direct_error"] = f"{type(error).__name__}: {error}"
        try:
            coefficient = Add(x**2, -value, evaluate=False)
            equation = Add(x**2 * f.diff(x, 2), x * f.diff(x), coefficient * f, evaluate=False)
            record["equation"] = str(equation)
            solver = SecondLinearBessel(SingleODEProblem(equation, f, x))
            record["matched"] = solver.matches()
        except Exception as error:
            record["error"] = f"{type(error).__name__}: {error}"
        constructed[name] = record
        print(case, record, flush=True)
finally:
    sys.settrace(None)

assert len(original) == 12
assert all("error" not in result for result in original.values()), original
assert events
output = state / "sympy-bessel-additional-runtime.json"
output.write_text(
    json.dumps({"original_match_results": original, "constructed_zero_cases": constructed, "events": events}, indent=2)
    + "\n",
    encoding="utf-8",
)
print("Saved", output)
