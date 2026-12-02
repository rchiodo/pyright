import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import jax
import jaxlib
import numpy
from jax._src.export import shape_poly, shape_poly_decision


ROOT = Path(r"Q:\src\primer-cmp\base\projects\jax")
SOURCE = ROOT / r"jax\_src\export\shape_poly_decision.py"
TEST = ROOT / r"tests\shape_poly_test.py"
TARGET_LINES = {205, 209, 212}
assert Path(shape_poly_decision.__file__).resolve() == SOURCE.resolve()
events = []
active_frames = {}
case = ""


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def trace(frame, event, result):
    if Path(frame.f_code.co_filename) != SOURCE or frame.f_code.co_name != "combine_term_with_existing":
        return None
    key = id(frame)
    if event == "call":
        active_frames[key] = []
    elif event == "line" and frame.f_lineno in TARGET_LINES:
        local = frame.f_locals
        pending = active_frames[key]
        marker = (frame.f_lineno, len(local["acc"]))
        if marker not in {(item["line"], item["index"]) for item in pending}:
            pending.append(
                {
                    "case": case,
                    "line": frame.f_lineno,
                    "index": marker[1],
                    "term": str(local["t"]),
                    "term_is_constant": local["t"].is_constant,
                    "lower": str(local["t_lb"]),
                    "upper": str(local["t_ub"]),
                }
            )
    elif event == "return":
        pending = active_frames.pop(key)
        if result is not None:
            for item in pending:
                value = result[item.pop("index")][1]
                item["result_type"] = type_name(value)
                item["result"] = str(value)
                events.append(item)
    return trace


class Assertions:
    def assertSetEqual(self, actual, expected):
        assert actual == expected, (actual, expected)


tree = ast.parse(TEST.read_text(encoding="utf-8"), filename=str(TEST))
methods = [
    node
    for node in ast.walk(tree)
    if isinstance(node, ast.FunctionDef) and node.name == "test_unit_combine_term_with_constraints"
]
assert len(methods) == 1 and not methods[0].decorator_list
namespace = {"shape_poly": shape_poly, "shape_poly_decision": shape_poly_decision}
exec(compile(ast.fix_missing_locations(ast.Module(methods, [])), str(TEST), "exec"), namespace)

sys.settrace(trace)
try:
    case = "original test_unit_combine_term_with_constraints"
    namespace[methods[0].name](Assertions())

    case = "constructed public bounds a >= 4 and a <= 4"
    (a,) = shape_poly.symbolic_shape("a", constraints=("a >= 4", "a <= 4"))
    assert isinstance(a, shape_poly._DimExpr)
    decision = shape_poly_decision._DecisionByElimination(a.scope).initialize()
    equal_bounds = decision.combine_term_with_existing(a._to_term(), 2, scope=a.scope)
    assert equal_bounds and equal_bounds[0][0] == shape_poly.Comparator.EQ
    assert isinstance(equal_bounds[0][1], shape_poly._DimExpr)

    case = "direct internal constant-term control"
    scope = shape_poly.SymbolicScope()
    decision = shape_poly_decision._DecisionByElimination(scope)
    constant_term = shape_poly._DimTerm_one
    decision._term_bounds[constant_term] = (1, 1)
    constant_result = decision.combine_term_with_existing(constant_term, 1, scope=scope)
    assert constant_result and type(constant_result[0][1]) is int
finally:
    sys.settrace(None)

original = [event for event in events if event["case"].startswith("original")]
assert {event["line"] for event in original} >= {209, 212}
assert all(not event["term_is_constant"] and event["result_type"].endswith("._DimExpr") for event in original)
assert any(event["line"] == 205 and event["case"].startswith("constructed public") for event in events)
assert any(event["term_is_constant"] and event["result_type"] == "builtins.int" for event in events)

status = subprocess.run(
    ["git", "-C", str(ROOT), "status", "--short"], capture_output=True, text=True, check=True
).stdout.strip()
revision = subprocess.run(
    ["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
output = {
    "python": sys.version,
    "executable": sys.executable,
    "jax": jax.__version__,
    "jaxlib": jaxlib.__version__,
    "numpy": numpy.__version__,
    "project_revision": revision,
    "project_status": status,
    "source_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (SOURCE, TEST)},
    "original_test": "tests/shape_poly_test.py::test_unit_combine_term_with_constraints",
    "original_test_result": "passed using the original undecorated method with assertSetEqual shim",
    "events_by_case_and_line": {
        f"{case_name}: {line}": count
        for (case_name, line), count in Counter((item["case"], item["line"]) for item in events).items()
    },
    "events": events,
    "limitations": [
        "The original test method was extracted unchanged and run with an assertion shim, not under its full test harness.",
        "The equal-bounds case is a constructed use of the public symbolic_shape constraints.",
        "The constant-term control directly mutates internal decision state; normal production callers skip constant terms.",
        "Runtime uses Python 3.13; primer analysis used Python 3.11.",
    ],
}
target = Path(__file__).with_name("jax-shape-constraints-runtime.json")
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Passed original method and constructed controls.")
print(output["events_by_case_and_line"])
print("Saved", target)
