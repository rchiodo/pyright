import importlib.util
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
ode_file = project / "sympy" / "solvers" / "ode" / "ode.py"
radsimp_file = project / "sympy" / "simplify" / "radsimp.py"
test_file = project / "sympy" / "solvers" / "ode" / "tests" / "test_ode.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Eq, Expr, Function, S, diff, log, sin, symbols
from sympy.core.relational import Equality
from sympy.simplify.simplify import logcombine
from sympy.solvers.ode.ode import classify_sysode, odesimp, sysode_linear_2eq_order1


spec = importlib.util.spec_from_file_location("primer_sympy_ode_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)
lines = (1455, 1759, 1760, 1761, 3008)
hits = {line: 0 for line in lines}
observations = {line: [] for line in lines}
collect_results = {1455: [], 3008: []}
case = None


def describe(value):
    return {
        "type": type(value).__name__,
        "module": type(value).__module__,
        "value": str(value),
        "is_expr": isinstance(value, Expr),
        "is_equality": isinstance(value, Equality),
        "has_lhs": hasattr(value, "lhs"),
        "has_rhs": hasattr(value, "rhs"),
    }


def trace(frame, event, result):
    if frame.f_code.co_filename == str(ode_file) and event == "line":
        line = frame.f_lineno
        if line in hits:
            hits[line] += 1
            variable = "i" if line in (1455, 3008) else "newi"
            observations[line].append(
                {"case": case, "variable": variable, "value": describe(frame.f_locals[variable])}
            )
    elif (
        frame.f_code.co_filename == str(radsimp_file)
        and frame.f_code.co_name == "collect_const"
        and event == "return"
        and result is not None
    ):
        caller = frame.f_back
        if caller and caller.f_code.co_filename == str(ode_file) and caller.f_lineno in collect_results:
            collect_results[caller.f_lineno].append({"case": case, "value": describe(result)})
    return trace


t = symbols("t")
a, b = symbols("a b", cls=Function)
equations = (
    Eq(diff(a(t), t), t * a(t) + b(t)),
    Eq(diff(b(t), t), 2 * t * a(t) + (1 - t) * b(t)),
)
additive_equations = (
    Eq(diff(a(t), t), t * (t + 1) * a(t) + (t + 1) * b(t)),
    Eq(diff(b(t), t), (t * (t + 1) + 1) * a(t) + t * b(t)),
)
x = symbols("x")
f = Function("f")
implicit = Eq(log(sin(f(x)) + f(x)), 0)
sys.settrace(trace)
try:
    case = "original_test_dsolve_all_hint"
    tests.test_dsolve_all_hint()
    case = "constructed_type6_system"
    match = classify_sysode(equations)
    assert match["type_of_equation"] == "type6", match["type_of_equation"]
    solution = sysode_linear_2eq_order1(match)
    case = "constructed_additive_type6_system"
    additive_match = classify_sysode(additive_equations)
    assert additive_match["type_of_equation"] == "type6"
    additive_solution = sysode_linear_2eq_order1(additive_match)
    case = "constructed_implicit_equality"
    implicit_solution = odesimp(
        diff(f(x), x),
        implicit,
        f(x),
        "1st_homogeneous_coeff_subs_dep_div_indep",
    )
finally:
    sys.settrace(None)

assert all(hits.values()), hits
assert collect_results[1455] and collect_results[3008]
assert all(
    item["value"]["is_expr"]
    for results in collect_results.values()
    for item in results
)
assert all(
    any(item["value"]["type"] == "Add" for item in results)
    for results in collect_results.values()
)
assert all(
    item["value"]["is_equality"] and item["value"]["has_lhs"] and item["value"]["has_rhs"]
    for line in (1759, 1760, 1761)
    for item in observations[line]
)

p, q = symbols("p q", positive=True)
unevaluated_equality = Eq(log(p * q), log(p) + log(q), evaluate=False)
combined = logcombine(unevaluated_equality, force=True)
assert combined is S.true
assert not hasattr(combined, "lhs") and not hasattr(combined, "rhs")

output = state / "sympy-ode-inference-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": ["test_dsolve_all_hint"],
            "constructed_system_type": match["type_of_equation"],
            "constructed_system_solution": str(solution),
            "constructed_additive_system_solution": str(additive_solution),
            "constructed_implicit_solution": str(implicit_solution),
            "line_hits": hits,
            "line_observations": observations,
            "collect_const_results": collect_results,
            "equality_reduces_to_boolean": {
                "input": describe(unevaluated_equality),
                "result": describe(combined),
            },
            "scope_and_limits": [
                "The original test_dsolve_all_hint is unmodified. The two-variable system and implicit equality are separate constructed inputs, not claims that the test covered those cases.",
                "Both selected systems pass through classify_sysode and the type6 legacy solver, reaching both collect_const call sites. Returned expressions include Add values and support Mul.make_args for these inputs.",
                "logcombine can turn an explicitly unevaluated Equality into BooleanTrue, which has no lhs or rhs. This standalone control does not show that the constructed Boolean reaches odesimp's original line; expression and Mul diagnostics also remain there on the candidate.",
                "The selected scenarios do not prove the return type for all custom SymPy expressions or all ODE hints.",
                "A generated sympy._version module is injected in memory because the primer fixture checkout lacks it.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Traced ODE test and controls:", output)
