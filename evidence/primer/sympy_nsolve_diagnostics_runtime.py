import importlib.util
import json
from pathlib import Path
import sys
import traceback
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
test_file = project / "sympy" / "solvers" / "tests" / "test_numeric.py"
solver_file = project / "sympy" / "solvers" / "solvers.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Symbol
from sympy.solvers import nsolve


spec = importlib.util.spec_from_file_location("primer_sympy_solver_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

lines = (24, 37, 94, 99, 147)
hits = {line: 0 for line in lines}
observations = {line: [] for line in lines}


def describe(value):
    return {
        "type": type(value).__name__,
        "module": type(value).__module__,
        "value": str(value),
    }


def trace(frame, event, result):
    if frame.f_code.co_filename == str(test_file) and event == "line":
        line = frame.f_lineno
        if line in hits:
            hits[line] += 1
            variable = {24: "ans", 94: "q", 99: "sol"}.get(line)
            if variable and variable in frame.f_locals:
                observations[line].append(
                    {"source": f"local {variable}", "result": describe(frame.f_locals[variable])}
                )
    elif (
        frame.f_code.co_filename == str(solver_file)
        and frame.f_code.co_name == "nsolve"
        and event == "return"
        and result is not None
    ):
        caller = frame.f_back
        while caller and caller.f_code.co_filename != str(test_file):
            caller = caller.f_back
        if caller and caller.f_lineno in lines:
            observations[caller.f_lineno].append(
                {"source": "nsolve return", "result": describe(result)}
            )
    return trace


passing = []
xfail_outcome = None
sys.settrace(trace)
try:
    try:
        tests.test_nsolve_fail.__wrapped__()
    except (ArithmeticError, AssertionError, TypeError, ValueError) as error:
        xfail_outcome = {
            "type": type(error).__name__,
            "message": str(error),
            "frames": [
                {"file": entry.filename, "line": entry.lineno}
                for entry in traceback.extract_tb(error.__traceback__)
            ],
        }
    else:
        xfail_outcome = {"type": "returned"}
    for name in (
        "test_nsolve",
        "test_increased_dps",
        "test_nsolve_precision",
        "test_issue_31039",
        "test_nsolve_dict_kwarg",
    ):
        getattr(tests, name)()
        passing.append(name)
finally:
    sys.settrace(None)

assert all(hits[line] for line in (37, 94, 99, 147)), hits
assert all(observations[line] for line in (37, 94, 99, 147)), observations

x, y = Symbol("x"), Symbol("y")
single_plain = nsolve(x - 1, x, 0)
multiple_plain = nsolve((x - 1, y - 2), (x, y), (0, 0))
single_dict = nsolve(x - 1, x, 0, dict=True)
multiple_dict = nsolve((x - 1, y - 2), (x, y), (0, 0), dict=True)
assert isinstance(single_dict, list) and len(single_dict) == 1
assert isinstance(multiple_dict, list) and len(multiple_dict) == 1
assert set(single_dict[0]) == {x}
assert set(multiple_dict[0]) == {x, y}
assert all(
    not isinstance(key, bytes) and not isinstance(value, bytes)
    for solution in (single_dict[0], multiple_dict[0])
    for key, value in solution.items()
)


def describe_solution(solution):
    return [
        {"key": describe(key), "value": describe(value)}
        for key, value in solution.items()
    ]


output = state / "sympy-nsolve-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": passing,
            "original_xfail_body": xfail_outcome,
            "line_hits": hits,
            "line_observations": observations,
            "controls": {
                "single_plain": describe(single_plain),
                "multiple_plain": describe(multiple_plain),
                "single_dict": describe_solution(single_dict[0]),
                "multiple_dict": describe_solution(multiple_dict[0]),
            },
            "scope_and_limits": [
                "The original test_nsolve_fail is marked XFAIL; its original body is called through __wrapped__, and its exception is recorded rather than described as a passing test.",
                "The other five original test functions pass. Trace events capture nsolve's return or the actual previously assigned local used by each reached diagnostic line.",
                "dict=True is documented to return a list of solution mappings; selected one- and two-variable controls contain Symbol keys and SymPy Float values, not bytes. No claim is made about every untyped or custom input.",
                "A generated sympy._version module is injected in memory because the primer fixture checkout lacks it.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Traced original numerical-solver tests and controls:", output)
