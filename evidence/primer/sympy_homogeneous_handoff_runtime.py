import importlib.util
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source_file = project / "sympy" / "solvers" / "ode" / "single.py"
test_file = project / "sympy" / "solvers" / "ode" / "tests" / "test_ode.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Eq, S, log, symbols
from sympy.core.relational import Equality
from sympy.simplify.simplify import logcombine


spec = importlib.util.spec_from_file_location("primer_sympy_homogeneous_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

returns = []
case = None


def describe(value):
    return {
        "type": type(value).__name__,
        "repr": str(value)[:400],
        "is_equality": isinstance(value, Equality),
        "has_lhs": hasattr(value, "lhs"),
    }


def trace_local(frame, event, result):
    if event == "return" and result is not None:
        assert isinstance(result, list) and len(result) == 1
        returns.append(
            {
                "case": case,
                "method_line": frame.f_code.co_firstlineno,
                "solver_type": type(frame.f_locals["self"]).__name__,
                "logcombine_result": describe(frame.f_locals["sol"]),
                "returned_solution": describe(result[0]),
            }
        )
    return trace_local


def trace_calls(frame, event, arg):
    if (
        event == "call"
        and frame.f_code.co_filename == str(source_file)
        and frame.f_code.co_firstlineno in (1536, 1663)
    ):
        return trace_local
    return None


tests.test_dsolve_all_hint()
sys.settrace(trace_calls)
try:
    case = "test_dsolve_all_hint"
    tests.test_dsolve_all_hint()
    case = "test_dsolve_options"
    tests.test_dsolve_options()
finally:
    sys.settrace(None)

assert {1536, 1663} <= {item["method_line"] for item in returns}
assert all(item["returned_solution"]["is_equality"] for item in returns)
assert all(item["logcombine_result"]["is_equality"] for item in returns)

p, q = symbols("p q", positive=True)
relation = Eq(log(p * q), log(p) + log(q), evaluate=False)
combined = logcombine(relation, force=True)
assert combined is S.true
try:
    combined.lhs
except AttributeError as error:
    invalid_lhs = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("BooleanTrue unexpectedly had an lhs")

output = state / "sympy-homogeneous-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": ["test_dsolve_all_hint", "test_dsolve_options"],
            "returns": returns,
            "generic_logcombine_control": {
                "input": describe(relation),
                "result": describe(combined),
                "lhs_error": invalid_lhs,
            },
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Recorded {len(returns)} original-test homogeneous solver returns")
print("Saved", output)
