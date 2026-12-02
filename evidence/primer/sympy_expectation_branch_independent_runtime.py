import importlib.util
import json
import sys
import types
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
assert Path(sys.path[0]).resolve() == here
sys.path.pop(0)
sys.path.insert(0, str(root))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
import sympy
from sympy import Basic
from sympy.stats import Expectation, Normal
from sympy.stats.rv import is_random
from sympy.stats.symbolic_multivariate_probability import ExpectationMatrix


source = root / "sympy" / "stats" / "tests" / "test_symbolic_multivariate.py"
spec = importlib.util.spec_from_file_location("primer_sympy_multivariate_tests", source)
assert spec is not None and spec.loader is not None
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
factories = {
    Expectation.__new__.__code__: "Expectation",
    ExpectationMatrix.__new__.__code__: "ExpectationMatrix",
}


def describe(value):
    return {
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
        "repr": str(value), "is_matrix": bool(value.is_Matrix), "is_random": bool(is_random(value)),
        "has_shape": hasattr(value, "shape"), "has_rows": hasattr(value, "rows"),
        "has_cols": hasattr(value, "cols"), "has_expand": hasattr(value, "expand"),
    }


def execute(value):
    events = []

    def trace(frame, event, result):
        if event == "return" and frame.f_code in factories:
            expr = frame.f_locals["expr"]
            events.append({
                "factory": factories[frame.f_code], "input_after_sympify": describe(expr),
                "result": describe(result), "returns_input": result is expr,
            })
        return trace

    sys.settrace(trace)
    try:
        result = Expectation(value)
    finally:
        sys.settrace(None)
    return {"input": describe(value), "result": describe(result), "factory_returns": events}


cases = {
    "original_X": fixture.X,
    "original_m1_X2": fixture.m1 * fixture.X2,
    "original_A2_m1_B2_X2": fixture.A2 * fixture.m1 * fixture.B2 * fixture.X2,
    "scalar": Normal("scalar_control", 0, 1),
    "basic": Basic(),
}
runtime = {name: execute(value) for name, value in cases.items()}
coordinator = json.loads((other / "sympy-expectation-branch-audit.json").read_text(encoding="utf-8"))
assert runtime == coordinator["runtime"]
for name in ("original_X", "original_m1_X2", "original_A2_m1_B2_X2"):
    case = runtime[name]
    assert case["input"]["is_matrix"] and case["input"]["is_random"]
    assert case["result"]["type"].endswith(".ExpectationMatrix")
    assert [event["factory"] for event in case["factory_returns"]] == ["ExpectationMatrix", "Expectation"]
    assert case["result"]["has_expand"]
assert all(runtime["original_X"]["result"][f"has_{name}"] for name in ("shape", "rows", "cols"))
assert not any(runtime["scalar"]["result"][f"has_{name}"] for name in ("shape", "rows", "cols"))
assert not runtime["basic"]["result"]["has_expand"] and runtime["basic"]["factory_returns"][0]["returns_input"]
result = {
    "python": sys.version, "interpreter": sys.executable, "sympy": sympy.__version__,
    "runtime": runtime, "all_branch_observations_match_coordinator": True,
    "limitations": [
        "Fixed matrix inputs only; generic scalar and Basic inputs legitimately trigger the new warnings.",
        "The generated sympy._version module is injected in memory.",
    ],
}
(here / "sympy-expectation-branch-independent-runtime.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Factory branches for all three exact fixture inputs and generic controls reproduced.")
