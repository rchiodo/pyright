import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import types


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / r"sympy\tensor\tests\test_tensor.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))
from sympy import Expr, S

spec = importlib.util.spec_from_file_location("primer_tensor_one_tests", source)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
tests = ("test_valued_canon_bp_swapaxes", "test_TensMul_data")
results = {}
for name in tests:
    getattr(module, name)()
    results[name] = {"uninstrumented": "passed"}

hits = {1701: [], 1707: [], 1793: []}
line_hits = {1701: 0, 1707: 0, 1793: 0}


def describe(value):
    return {"type": type(value).__name__, "value": str(value)}


def trace(frame, event, result):
    if frame.f_code.co_filename == str(source) and event == "line" and frame.f_lineno in line_hits:
        line = frame.f_lineno
        line_hits[line] += 1
        if line == 1701:
            hits[line].append(describe(frame.f_locals["e2"]))
        elif line == 1707:
            hits[line].append(describe(frame.f_locals["o2"]))
    elif event == "return":
        caller = frame.f_back
        if (
            caller is not None
            and caller.f_code.co_filename == str(source)
            and caller.f_lineno == 1793
            and frame.f_code.co_name == "canon_bp"
        ):
            hits[1793].append(describe(result))
    return trace


sys.settrace(trace)
try:
    for name in tests:
        getattr(module, name)()
        results[name]["instrumented"] = "passed"
finally:
    sys.settrace(None)

assert line_hits == {1701: 16, 1707: 64, 1793: 1}, line_hits
assert len(hits[1701]) == 16 and len(hits[1707]) == 64 and len(hits[1793]) >= 1
assert all(value["type"] == "TensMul" for observations in hits.values() for value in observations)
assert isinstance(S.One, Expr)
errors = {}
for name, operation in {
    "index": lambda: S.One[0],
    "data": lambda: S.One.data,
}.items():
    try:
        operation()
    except (TypeError, AttributeError) as error:
        errors[name] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(f"Expected One.{name} to fail")

revision = subprocess.run(
    ["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
payload = {
    "project_revision": revision,
    "python_version": sys.version,
    "python_executable": sys.executable,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "tests": results,
    "line_hits": line_hits,
    "canonical_results": hits,
    "one_is_expr": True,
    "one_member_errors": errors,
    "limitations": [
        "Only these deterministic original fixtures were executed; general tensor return types remain broad.",
        "The SymPy checkout requires an in-memory generated-version shim.",
    ],
}
output = here / "sympy-tensor-one-fixed-runtime.json"
output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified original tensor fixture paths:", output)
