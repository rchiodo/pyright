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
source = project / r"sympy\series\limits.py"
probe = here / "sympy_limit_basic_substitution_probe.py"
venv = project.parent / "_sympy_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
config = here / "sympy-ellipse-details-config.json"
versions = ("a28cce407", "e73e6c209", "3e6e26db5", "2981f9f1c")
previous = here / "released-sympy-jax-independent-audit.json"
old = json.loads(previous.read_text(encoding="utf-8"))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))
cases = runpy.run_path(str(probe))

events = []
active_case = None


def trace(frame, event, result):
    if frame.f_code.co_filename == str(source) and frame.f_code.co_name == "doit":
        if event == "line" and frame.f_lineno in (348, 351, 361):
            value = frame.f_locals.get("newe")
            events.append({
                "case": active_case,
                "line": frame.f_lineno,
                "receiver": type(value).__name__ if value is not None else None,
            })
    return trace


runtime = {}
for case, expected_line, expected_error in (
    ("original_leadterm_failure", 351, "'Basic' object has no attribute 'leadterm'"),
    ("original_fallback_failure", 361, "'LeadTermOnly' object has no attribute 'as_leading_term'"),
):
    active_case = case
    sys.settrace(trace)
    try:
        cases[case]()
    except AttributeError as error:
        frames = traceback.extract_tb(error.__traceback__)
        runtime[case] = {
            "exception": f"{type(error).__name__}: {error}",
            "traceback_tail": [
                {"file": frame.filename, "line": frame.lineno, "function": frame.name}
                for frame in frames[-3:]
            ],
        }
    else:
        raise AssertionError(f"{case} unexpectedly succeeded")
    finally:
        sys.settrace(None)
    assert runtime[case]["exception"] == f"AttributeError: {expected_error}"
    assert runtime[case]["traceback_tail"][-1]["file"] == str(source)
    assert runtime[case]["traceback_tail"][-1]["line"] == expected_line
    assert any(event["case"] == case and event["line"] == expected_line for event in events)
assert cases["ordinary_control"]() == 1
runtime["ordinary_control"] = {"result": "1"}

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
        "--outputjson", "--project", str(config), "--typeshedpath", str(snapshot / "typeshed"), str(probe),
    ]
    process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.returncode, process.stderr)
    output = json.loads(process.stdout)
    static[sha] = {
        "command": command,
        "cwd": str(project),
        "exit_code": process.returncode,
        "summary": output["summary"],
        "diagnostics": output["generalDiagnostics"],
    }
    print(sha, output["summary"], flush=True)
assert all(not result["diagnostics"] for result in static.values()), static
for identifier, member in ((2451, "leadterm"), (2452, "as_leading_term")):
    matches = old["diagnostics"][str(identifier)]
    for scope in ("full:a28cce407", "sweep:e73e6c209"):
        assert len(matches[scope]["matches"]) == 1
        assert matches[scope]["matches"][0]["rule"] == "reportAttributeAccessIssue"
        assert f'attribute "{member}" for class "Basic"' in matches[scope]["matches"][0]["message"]
    for scope in ("sweep:3e6e26db5", "full:2981f9f1c"):
        assert not matches[scope]["matches"]
revision = subprocess.run(
    ["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
evidence = {
    "ids": [2451, 2452],
    "project_revision": revision,
    "python_version": sys.version,
    "python_executable": sys.executable,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "probe": str(probe),
    "probe_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
    "config": str(config),
    "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
    "runtime": runtime,
    "events": events,
    "static": static,
    "original_diagnostic_evidence": str(previous),
    "original_diagnostics": {str(identifier): old["diagnostics"][str(identifier)] for identifier in (2451, 2452)},
    "limitations": [
        "Both failures use constructed Expr subclasses that return non-Expr Basic values from _eval_subs.",
        "The original Basic._eval_subs annotation permits Basic | None; no claim is made that ordinary inputs fail.",
        "Original exact-parent transitions use the 187-file changed-project scope, not full-project parent builds.",
        "The shallow SymPy checkout needs an in-memory _version shim.",
    ],
}
output = here / "sympy-limit-basic-substitution-audit.json"
output.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified two public limit failures and their static acceptance:", output)
