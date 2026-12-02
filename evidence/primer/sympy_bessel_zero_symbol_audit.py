import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import traceback
import types


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
venv = project.parent / "_sympy_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
source = here / "sympy_bessel_zero_symbol_repro.py"
config = here / "sympy-ellipse-details-config.json"
versions = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")

version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))
from sympy import Float, Symbol, Wild, factor

module = runpy.run_path(str(source))
match_bessel = module["match_bessel"]
classify_bessel = module["classify_bessel"]
ZeroSymbol = module["ZeroSymbol"]
source_file = project / r"sympy\solvers\ode\single.py"
case = None
events = []


def trace(frame, event, result):
    if frame.f_code.co_filename != str(source_file):
        return trace
    if event == "line" and frame.f_lineno in (2754, 2757):
        variables = frame.f_locals
        coefficient = variables["_coeff2"][variables["b"]]
        item = {
            "case": case,
            "line": frame.f_lineno,
            "coefficient": str(coefficient),
            "coefficient_class": type(coefficient).__name__,
            "equals_zero": coefficient == 0,
            "is_zero": coefficient.is_zero,
            "truth_value": bool(coefficient),
        }
        if frame.f_lineno == 2757:
            match = factor(coefficient).match(variables["d4"] ** 2)
            item["matched"] = match is not None
            item["match"] = str(match)
        events.append(item)
    elif event == "exception" and frame.f_lineno == 2757:
        exception_type, exception, _ = result
        events.append({"case": case, "exception": f"{exception_type.__name__}: {exception}"})
    return trace


x = Symbol("x")
f = module["Function"]("f")(x)
wild = Wild("d4", exclude=[x, f, f.diff(x)])
control_values = {
    "custom_zero_symbol": ZeroSymbol("z", zero=True),
    "standard_zero_assumed_symbol": Symbol("z", zero=True),
    "floating_zero": Float(0),
}
runtime = {}
for case, coefficient in control_values.items():
    direct_match = factor(coefficient).match(wild**2)
    result = {
        "coefficient": str(coefficient),
        "coefficient_class": type(coefficient).__name__,
        "is_zero": coefficient.is_zero,
        "equals_zero": coefficient == 0,
        "truth_value": bool(coefficient),
        "direct_match": str(direct_match),
    }
    sys.settrace(trace)
    try:
        result["matches"] = match_bessel(coefficient)
    except Exception as error:
        result["exception"] = f"{type(error).__name__}: {error}"
    finally:
        sys.settrace(None)
    runtime[case] = result

for control_name, coefficient in control_values.items():
    case = control_name + "_public"
    sys.settrace(trace)
    try:
        classify_bessel(coefficient)
    except Exception as error:
        runtime[case] = {
            "exception": f"{type(error).__name__}: {error}",
            "traceback_tail": [
                {"file": frame.filename, "line": frame.lineno, "function": frame.name}
                for frame in traceback.extract_tb(error.__traceback__)[-3:]
            ],
        }
    else:
        runtime[case] = {"success": True}
    finally:
        sys.settrace(None)

assert runtime["custom_zero_symbol"]["is_zero"] is True
assert runtime["custom_zero_symbol"]["equals_zero"] is False
assert runtime["custom_zero_symbol"]["truth_value"] is False
assert runtime["custom_zero_symbol"]["direct_match"] == "None"
assert runtime["custom_zero_symbol"]["exception"] == "TypeError: 'NoneType' object is not subscriptable"
assert runtime["standard_zero_assumed_symbol"]["matches"] is True
assert runtime["floating_zero"]["matches"] is True
assert runtime["custom_zero_symbol_public"]["exception"] == "TypeError: 'NoneType' object is not subscriptable"
assert runtime["custom_zero_symbol_public"]["traceback_tail"][-1]["line"] == 2757
assert runtime["standard_zero_assumed_symbol_public"]["success"] is True
assert runtime["floating_zero_public"]["success"] is True
assert any(
    event["case"] == "custom_zero_symbol" and event.get("line") == 2757 and not event["matched"]
    for event in events
)
assert any(event["case"] == "custom_zero_symbol" and event.get("exception") for event in events)

env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv),
    "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
static = {}
for sha in versions:
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--project", str(config), "--typeshedpath", str(snapshot / "typeshed"), str(source),
    ]
    process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.returncode, process.stderr)
    output = json.loads(process.stdout)
    diagnostics = output["generalDiagnostics"]
    static[sha] = {
        "command": command,
        "cwd": str(project),
        "exit_code": process.returncode,
        "stderr": process.stderr,
        "summary": output["summary"],
        "diagnostics": diagnostics,
    }
    print(sha, output["summary"], flush=True)

assert all(not result["diagnostics"] for result in static.values()), static
prior_audit = here / "sympy-solver-handoffs-independent-audit.json"
original_warning = json.loads(prior_audit.read_text(encoding="utf-8"))["static_diagnostics"]["3182"]
for scope in ("full", "selected"):
    for sha in versions:
        diagnostics = original_warning[f"{scope}:{sha}"]
        if sha in ("a28cce407", "bd343ad2a"):
            assert not diagnostics
        else:
            assert len(diagnostics) == 1
            assert diagnostics[0]["rule"] == "reportOptionalSubscript"
            assert diagnostics[0]["message"] == 'Object of type "None" is not subscriptable'
revision = subprocess.run(
    ["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
evidence = {
    "project_revision": revision,
    "python_version": sys.version,
    "python_executable": sys.executable,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "config": str(config),
    "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
    "runtime": runtime,
    "events": events,
    "static": static,
    "original_warning_evidence": str(prior_audit),
    "original_warning": original_warning,
    "limitations": [
        "The failing input is a custom Symbol subclass with zero-valued truthiness; no built-in failing ODE was found.",
        "The subclass inherits the ordinary SymPy matcher and has is_zero=True but is not structurally equal to 0.",
        "The scratch SymPy checkout needs an in-memory _version shim.",
    ],
}
output = here / "sympy-bessel-zero-symbol-audit.json"
output.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", output)
