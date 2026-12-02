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

from sympy.core.function import AppliedUndef
from sympy.solvers.ode.single import Separable, SeparableReduced, SingleODEProblem


spec = importlib.util.spec_from_file_location("primer_sympy_single_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

case = None
updates = []
returns = []


def describe(value):
    return {
        "type": type(value).__name__,
        "module": type(value).__module__,
        "repr": str(value)[:300],
        "is_applied_undefined_function": isinstance(value, AppliedUndef),
        "has_dummy_index": hasattr(value, "dummy_index"),
    }


def trace(frame, event, result):
    if (
        frame.f_code.co_filename != str(source_file)
        or not isinstance(frame.f_locals.get("self"), SeparableReduced)
    ):
        return trace

    if event == "line" and frame.f_lineno == 1409:
        values = frame.f_locals["self"].r2
        assert set(values) == {"t", "power", "u"}
        updates.append({"case": case, "values": {key: describe(value) for key, value in values.items()}})
    elif event == "return" and frame.f_code.co_name == "_get_match_object":
        assert len(result) == 4
        returns.append(
            {
                "case": case,
                "first_type": type(result[0]).__name__,
                "second_type": type(result[1]).__name__,
                "third": describe(result[2]),
                "fourth": describe(result[3]),
            }
        )
    return trace


sys.settrace(trace)
try:
    case = "original_classify_ode_assertion"
    df = tests.f(tests.x).diff(tests.x)
    eq = (tests.x / tests.f(tests.x)) * df + tests.tan(
        tests.x**2 * tests.f(tests.x) / (tests.x**2 * tests.f(tests.x) - 1)
    )
    classified = tests.classify_ode(eq)
    assert classified == (
        "factorable",
        "separable_reduced",
        "lie_group",
        "separable_reduced_Integral",
    )

    examples = tests._get_examples_ode_sol_separable_reduced
    for name in ("separable_reduced_03", "separable_reduced_07"):
        case = name
        example = next(item for item in examples if item["example_name"] == name)
        result = tests._test_particular_example(example["hint"], example, solver_flag=True)
        assert result["msg"] == ""

    case = "constructed_consumer_from_original_example"
    example = next(item for item in examples if item["example_name"] == "separable_reduced_03")
    problem = SingleODEProblem(example["eq"], example["func"], tests.x)
    matcher = SeparableReduced(problem)
    assert matcher.matches()
    power = matcher.r2["power"]
    try:
        power.dummy_index
    except AttributeError as error:
        invalid_dummy_index = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError("A SymPy Integer unexpectedly had a dummy_index")

    case = "base_consumer_from_original_example"
    base_example = next(
        item for item in tests._get_examples_ode_sol_separable if item["example_name"] == "separable_01"
    )
    base_problem = SingleODEProblem(base_example["eq"], base_example["func"], tests.x)
    base_solver = Separable(base_problem)
    assert base_solver.matches()
    base_values = list(base_solver._get_match_object()[0].values())
    base_value = base_values[0]
    try:
        base_value.append(1)
    except AttributeError as error:
        invalid_append = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError("A SymPy expression unexpectedly supported append")
finally:
    sys.settrace(None)

cases = {"original_classify_ode_assertion", "separable_reduced_03", "separable_reduced_07"}
assert cases <= {item["case"] for item in updates}
assert {"separable_reduced_03", "separable_reduced_07"} <= {item["case"] for item in returns}
assert any(
    item["case"] == "separable_reduced_03"
    and not item["fourth"]["is_applied_undefined_function"]
    for item in returns
)
assert any(
    item["case"] == "separable_reduced_07"
    and item["fourth"]["is_applied_undefined_function"]
    for item in returns
)
assert any(not item["values"]["power"]["has_dummy_index"] for item in updates)

output = state / "sympy-separable-runtime.json"
output.write_text(
    json.dumps(
        {
            "classified": classified,
            "passing_original_examples": ["separable_reduced_03", "separable_reduced_07"],
            "constructed_consumer": {
                "power": describe(power),
                "dummy_index_error": invalid_dummy_index,
            },
            "base_consumer": {
                "values": [describe(value) for value in base_values],
                "append_error": invalid_append,
            },
            "updates": updates,
            "returns": returns,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Recorded {len(updates)} successful mapping updates and {len(returns)} match objects")
print("Saved", output)
