import importlib.util
import json
from pathlib import Path
import sys
import types
import warnings


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
expr_file = project / "sympy" / "core" / "expr.py"
operations_file = project / "sympy" / "core" / "operations.py"
test_file = project / "sympy" / "core" / "tests" / "test_expr.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Add, Basic, Expr, Mul, Symbol, symbols
from sympy.core.add import _unevaluated_Add
from sympy.core.mul import _unevaluated_Mul


spec = importlib.util.spec_from_file_location("primer_sympy_expr_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

targets = {
    260: "__neg__",
    1619: "coeff",
    1956: "as_independent",
    1975: "as_independent",
    2390: "extract_multiplicatively",
    2392: "extract_multiplicatively",
}
hits = {line: {} for line in targets}
examples = {line: [] for line in targets}
coeff_factors = []
case = None


def describe(value):
    description = {
        "type": type(value).__name__,
        "module": type(value).__module__,
        "is_expr": isinstance(value, Expr),
    }
    try:
        description["value"] = str(value)[:300]
    except Exception as error:
        description["render_error"] = f"{type(error).__name__}: {error}"
    return description


def original_test_line(frame):
    while frame:
        if frame.f_code.co_filename == str(test_file):
            return frame.f_lineno
        frame = frame.f_back
    return None


def trace(frame, event, result):
    line = frame.f_lineno
    if (
        event == "return"
        and frame.f_code.co_filename == str(expr_file)
        and targets.get(line) == frame.f_code.co_name
    ):
        hits[line][case] = hits[line].get(case, 0) + 1
        if sum(item["case"] == case for item in examples[line]) < 8:
            values = list(result) if isinstance(result, tuple) else [result]
            examples[line].append(
                {
                    "case": case,
                    "original_test_line": original_test_line(frame),
                    "self": describe(frame.f_locals["self"]),
                    "result": [describe(value) for value in values],
                }
            )
        assert all(isinstance(value, Expr) for value in (result if isinstance(result, tuple) else (result,)))
    elif (
        event == "return"
        and frame.f_code.co_filename == str(operations_file)
        and frame.f_code.co_name == "_from_args"
        and frame.f_back
        and frame.f_back.f_code.co_filename == str(expr_file)
        and frame.f_back.f_code.co_name == "<listcomp>"
        and frame.f_back.f_lineno == 1619
    ):
        assert isinstance(result, Expr)
        coeff_factors.append(
            {
                "case": case,
                "original_test_line": original_test_line(frame),
                "arguments": [describe(value) for value in frame.f_locals["args"]],
                "result": describe(result),
            }
        )
    return trace


sys.settrace(trace)
try:
    case = "original_test_coeff"
    tests.test_coeff()
    case = "original_test_as_independent"
    tests.test_as_independent()
    case = "original_test_extractions"
    tests.test_extractions()
    x, y, z = symbols("x y z")
    case = "constructed_negation"
    assert -x == Mul(-1, x)
    case = "constructed_add_extraction_with_content"
    assert (2*x*y + 2*x*z).extract_multiplicatively(x) == 2*y + 2*z
    case = "constructed_add_extraction_without_content"
    assert (x*y + x*z).extract_multiplicatively(x) == y + z
finally:
    sys.settrace(None)

assert all(hits.values()), hits
assert coeff_factors

singleton = Symbol("singleton")
singleton_helpers = {}
for name, result in (
    ("direct_add", Add._from_args((singleton,))),
    ("direct_mul", Mul._from_args((singleton,))),
    ("unevaluated_add", _unevaluated_Add(singleton)),
    ("unevaluated_mul", _unevaluated_Mul(singleton)),
):
    assert result is singleton
    singleton_helpers[name] = describe(result)


class NonExpr(Basic):
    is_commutative = True


counterexamples = []
for constructor in (Add, Mul):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            value = NonExpr()
            expression = constructor(Symbol("x"), value, evaluate=False)
            result = expression.as_independent(value)
            outcome = {
                "expression": describe(expression),
                "result": [describe(part) for part in result],
            }
        except Exception as error:
            outcome = {"error": f"{type(error).__name__}: {error}"}
    counterexamples.append(
        {
            "constructor": constructor.__name__,
            "outcome": outcome,
            "warnings": [str(item.message) for item in caught],
        }
    )

output = state / "sympy-expr-methods-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": [
                "test_coeff",
                "test_as_independent",
                "test_extractions",
            ],
            "return_line_hits": hits,
            "return_examples": examples,
            "coeff_inner_mul_factors": coeff_factors,
            "singleton_helper_results": singleton_helpers,
            "non_expr_constructor_controls": counterexamples,
            "scope_and_limits": [
                "Original tests run unchanged, and selected additional examples are separately labeled.",
                "All observed returns at the six target lines contain Expr instances; this does not prove the contract for every valid expression or custom subclass.",
                "Each singleton helper returns the Symbol itself, not an Add or Mul. The narrower inferred alternatives do not mean every concrete result is an Add or Mul.",
                "The non-Expr constructor controls intentionally violate the declared Expr-or-complex constructor contract and are reported separately.",
                "A generated sympy._version module is injected in memory because the primer fixture checkout lacks it.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Traced expression tests and controls:", output)
