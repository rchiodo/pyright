import importlib.util
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
core = project / "sympy" / "core"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Add, Basic, Expr, I, Mul, Pow, S, Symbol
from sympy.core.cache import clear_cache


def load_test_file(name):
    path = core / "tests" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"primer_sympy_{name}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


arit = load_test_file("test_arit")
power = load_test_file("test_power")
expression = load_test_file("test_expr")
original_tests = {
    "test__neg__": arit.test__neg__,
    "test_better_sqrt": power.test_better_sqrt,
    "test_power_with_noncommutative_mul_as_base": power.test_power_with_noncommutative_mul_as_base,
    "test_as_leading_term": expression.test_as_leading_term,
}
for test in original_tests.values():
    test()
clear_cache()

case = None
events = []
targets = {
    (str(core / "add.py"), "_eval_power"),
    (str(core / "mul.py"), "_eval_power"),
    (str(core / "mul.py"), "__neg__"),
    (str(core / "add.py"), "_eval_as_leading_term"),
    (str(core / "operations.py"), "_from_args"),
}


def describe(value):
    return {
        "type": type(value).__name__,
        "repr": str(value)[:300],
        "is_expr": isinstance(value, Expr),
        "is_none": value is None,
    }


def original_test_line(frame):
    while frame:
        if str(core / "tests") in frame.f_code.co_filename:
            return {"file": Path(frame.f_code.co_filename).name, "line": frame.f_lineno}
        frame = frame.f_back
    return None


def trace_local(frame, event, result):
    filename = frame.f_code.co_filename
    name = frame.f_code.co_name
    if event == "return" and filename == str(core / "mul.py") and name == "__neg__":
        events.append(
            {
                "case": case,
                "kind": "mul_negation_return",
                "test_location": original_test_line(frame),
                "self": describe(frame.f_locals["self"]),
                "result": describe(result),
            }
        )
    elif event == "return" and name == "_eval_power" and filename in (
        str(core / "add.py"), str(core / "mul.py")
    ):
        events.append(
            {
                "case": case,
                "kind": f"{Path(filename).stem}_power_return",
                "test_location": original_test_line(frame),
                "self": describe(frame.f_locals["self"]),
                "exponent": describe(frame.f_locals["expt"]),
                "result": describe(result),
            }
        )
    elif (
        event == "return"
        and filename == str(core / "operations.py")
        and name == "_from_args"
        and frame.f_back is not None
        and frame.f_back.f_code.co_filename == str(core / "mul.py")
        and frame.f_back.f_code.co_name == "_eval_power"
        and frame.f_back.f_lineno == 750
    ):
        events.append(
            {
                "case": case,
                "kind": "mul_power_base",
                "test_location": original_test_line(frame),
                "arguments": [describe(value) for value in frame.f_locals["args"]],
                "result": describe(result),
            }
        )
    elif (
        event == "line"
        and filename == str(core / "add.py")
        and name == "_eval_as_leading_term"
        and frame.f_lineno == 1124
    ):
        local = frame.f_locals
        raw = local["old"].func._from_args(local["infinite"])
        events.append(
            {
                "case": case,
                "kind": "add_infinite_leading_term",
                "test_location": original_test_line(frame),
                "infinite_arguments": [describe(value) for value in local["infinite"]],
                "raw_addition": describe(raw),
                "order": describe(local["o"]),
                "combined": describe(raw + local["o"]),
            }
        )
    return trace_local


def trace_calls(frame, event, arg):
    if event == "call" and (frame.f_code.co_filename, frame.f_code.co_name) in targets:
        return trace_local
    return None


sys.settrace(trace_calls)
try:
    for case, test in original_tests.items():
        test()

    x = Symbol("primer_x")
    nc1 = Symbol("primer_A", commutative=False)
    nc2 = Symbol("primer_B", commutative=False)
    case = "constructed_commutative_mul_power"
    assert isinstance((x * Symbol("primer_y"))._eval_power(S(2)), Expr)
    case = "constructed_single_noncommutative_mul_power"
    assert isinstance((x * nc1)._eval_power(S(2)), Expr)
    case = "constructed_two_noncommutative_mul_power"
    assert isinstance((nc1 * nc2)._eval_power(S(2)), Expr)
    case = "constructed_add_inverse"
    inverse = (S(3) + 4 * I)._eval_power(S.NegativeOne)
    assert isinstance(inverse, Expr)
    case = "constructed_unevaluated_infinite_sum"
    infinite = Add(S.Infinity, S.NegativeInfinity, x, evaluate=False)
    assert infinite._eval_as_leading_term(x, None, 1) is S.NaN
finally:
    sys.settrace(None)

assert {item["kind"] for item in events} == {
    "mul_negation_return",
    "add_power_return",
    "mul_power_return",
    "mul_power_base",
    "add_infinite_leading_term",
}
for item in events:
    if item["kind"].endswith("_return"):
        assert item["result"]["is_expr"] or (
            item["kind"] == "add_power_return" and item["result"]["is_none"]
        ), item
    elif item["kind"] == "mul_power_base":
        assert item["result"]["is_expr"], item
    else:
        assert item["raw_addition"]["is_expr"] and item["combined"]["is_expr"]
assert any(item["kind"] == "mul_power_base" and not item["arguments"] for item in events)
assert any(item["kind"] == "mul_power_base" and len(item["arguments"]) == 1 for item in events)
assert any(item["kind"] == "mul_power_base" and len(item["arguments"]) > 1 for item in events)

single = Symbol("primer_single")
singleton_helpers = {
    "add": describe(Add._from_args((single,))),
    "mul": describe(Mul._from_args((single,))),
    "mul_empty": describe(Mul._from_args(())),
    "add_empty": describe(Add._from_args(())),
    "invalid_add_basic": describe(Add._from_args((Basic(),))),
    "invalid_mul_basic": describe(Mul._from_args((Basic(),))),
}
assert singleton_helpers["add"]["type"] == "Symbol"
assert singleton_helpers["mul"]["type"] == "Symbol"
assert not singleton_helpers["invalid_add_basic"]["is_expr"]
assert not singleton_helpers["invalid_mul_basic"]["is_expr"]

singleton_consumers = {}
for name, value in (("add", Add._from_args((single,))), ("mul", Mul._from_args((single,)))):
    try:
        value.flatten([])
    except AttributeError as error:
        singleton_consumers[name] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(f"Singleton {name} unexpectedly provided flatten")

output = state / "sympy-core-assoc-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": list(original_tests),
            "traced_original_tests_also_passed": True,
            "events": events,
            "singleton_helpers": singleton_helpers,
            "singleton_consumers": singleton_consumers,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
print(f"Recorded {len(events)} core arithmetic events")
print("Saved", output)
