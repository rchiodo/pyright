import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import traceback
import types
import warnings


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / r"sympy\solvers\ode\ode.py"
bivariate_source = project / r"sympy\solvers\bivariate.py"
separation_source = project / r"sympy\simplify\simplify.py"
probe = here / "sympy_homogeneous_basic_probe.py"
limit_contract_probe = here / "sympy_limit_subs_contract_probe.py"
limit_original_probe = here / "sympy_limit_basic_substitution_probe.py"
venv = project.parent / "_sympy_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
config = here / "sympy-ellipse-details-config.json"
versions = ("a28cce407", "e73e6c209", "3e6e26db5", "543798c27", "cd578624f", "2981f9f1c")
previous = here / "independent-sympy-separatevars-consumers-audit.json"
old = json.loads(previous.read_text(encoding="utf-8"))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))
sys.path.append(str(here))
cases = runpy.run_path(str(probe))
limit_cases = runpy.run_path(str(limit_contract_probe))

events = []
active_case = None


def trace(frame, event, result):
    if (
        frame.f_code.co_filename == str(source)
        and frame.f_code.co_name == "homogeneous_order"
        and event == "line"
        and frame.f_lineno in (2347, 2350)
    ):
        value = frame.f_locals.get("eqs")
        events.append({
            "case": active_case,
            "line": frame.f_lineno,
            "source": "homogeneous_order",
            "receiver_type": type(value).__name__ if value is not None else None,
            "receiver_repr": repr(value) if value is not None else None,
        })
    if frame.f_code.co_filename == str(bivariate_source) and frame.f_code.co_name == "_linab":
        if event == "line" and frame.f_lineno == 115:
            value = frame.f_locals.get("dep")
            events.append({
                "case": active_case,
                "line": frame.f_lineno,
                "source": "_linab",
                "dependent_type": type(value).__name__,
                "dependent_repr": repr(value),
            })
    if (
        frame.f_code.co_filename == str(separation_source)
        and frame.f_code.co_name == "separatevars"
        and event == "return"
        and result is not None
    ):
        events.append({
            "case": active_case,
            "line": frame.f_lineno,
            "source": "separatevars:return",
            "result_type": type(result).__name__,
            "result_repr": repr(result),
        })
    return trace


runtime = {}
for case, target, line in (
    ("original_site_failure", source, 2350),
    ("bivariate_site_failure", bivariate_source, 115),
):
    active_case = case
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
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
        runtime[case]["warnings"] = [
            {"category": type(w.message).__name__, "message": str(w.message)} for w in captured
        ]
    assert runtime[case]["exception"] == "AttributeError: 'Basic' object has no attribute 'as_independent'"
    assert runtime[case]["traceback_tail"][-1]["file"] == str(target)
    assert runtime[case]["traceback_tail"][-1]["line"] == line
assert any(event["source"] == "homogeneous_order" and event["line"] == 2350
           and event["receiver_type"] == "Basic" for event in events)
assert any(event["source"] == "separatevars:return" and event["case"] == "bivariate_site_failure"
           and event["result_type"] == "Basic" for event in events)
assert any(w["category"] == "SymPyDeprecationWarning" and "non-Expr" in w["message"]
           for w in runtime["original_site_failure"]["warnings"])
assert cases["ordinary_control"]() == 2
runtime["ordinary_control"] = {"result": "2"}
ordinary = cases["bivariate_ordinary_control"]()
assert tuple(map(str, ordinary)) == ("2", "3", "x")
runtime["bivariate_ordinary_control"] = {"result": list(map(str, ordinary))}
substitution = cases["declared_expr_substitution"]()
assert type(substitution).__name__ == "Basic"
runtime["declared_expr_substitution"] = {
    "return_type": type(substitution).__name__,
    "return_repr": repr(substitution),
}
expansion = cases["declared_expr_expansion"]()
assert type(expansion).__name__ == "Basic"
runtime["declared_expr_expansion"] = {
    "return_type": type(expansion).__name__,
    "return_repr": repr(expansion),
}
for case, expected in (
    ("leadterm_declared_substitution", "Basic"),
    ("fallback_declared_substitution", "LeadTermOnly"),
):
    substitution = limit_cases[case]()
    assert type(substitution).__name__ == expected
    runtime[case] = {"return_type": expected, "return_repr": repr(substitution)}

invalid_line = next(
    index for index, line in enumerate(probe.read_text(encoding="utf-8").splitlines(), 1)
    if "return Basic().as_independent" in line
)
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
        "--outputjson", "--project", str(config), "--typeshedpath", str(snapshot / "typeshed"),
        str(probe), str(limit_contract_probe),
    ]
    process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
    assert process.returncode == 1 and not process.stderr, (sha, process.returncode, process.stderr)
    output = json.loads(process.stdout)
    diagnostics = output["generalDiagnostics"]
    assert len(diagnostics) == 1, (sha, diagnostics)
    diagnostic = diagnostics[0]
    assert diagnostic["range"]["start"]["line"] + 1 == invalid_line
    assert diagnostic["rule"] == "reportAttributeAccessIssue"
    assert 'attribute "as_independent" for class "Basic"' in diagnostic["message"]
    static[sha] = {
        "command": command,
        "cwd": str(project),
        "exit_code": process.returncode,
        "summary": output["summary"],
        "diagnostics": diagnostics,
    }
    print(sha, output["summary"], flush=True)

identities = {str(identifier): old["diagnostic_identities"][str(identifier)] for identifier in (2591, 2686)}
for identity in identities.values():
    for scope in ("release_full", "release_selected", "parent_selected"):
        assert len(identity[scope]["matching"]) == 1
    for scope in ("commit_selected", "main_selected", "main_full"):
        assert not identity[scope]["matching"]
    assert all(scope["same_start"] for scope in identity.values())
for scope in identities["2686"].values():
    assert len(scope["same_start"]) == (2 if scope["matching"] else 1)
    assert any('class "list[Unknown]"' in d["message"] for d in scope["same_start"])
original_events = {}
for identifier, file, line, field, count in (
    (2591, "sympy/solvers/bivariate.py", 115, "dep", 10),
    (2686, "sympy/solvers/ode/ode.py", 2350, "eqs", 13),
):
    original_events[str(identifier)] = [
        event for event in old["target_events"]
        if event.get("kind") == "line" and event.get("file") == file and event.get("line") == line
    ]
    assert len(original_events[str(identifier)]) == count
    assert all(event["values"][field]["is_expr"] for event in original_events[str(identifier)])
bivariate_returns = [
    event for event in old["target_events"]
    if event.get("kind") == "return" and event.get("file") == "sympy/solvers/bivariate.py"
    and event.get("line") == 115
]
assert len(bivariate_returns) == 10
assert all(event["value"]["is_expr"] for event in bivariate_returns)
revision = subprocess.run(
    ["git", "-C", str(project), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
).stdout.strip()
evidence = {
    "ids": [2591, 2686, 2451, 2452],
    "project_revision": revision,
    "python_version": sys.version,
    "python_executable": sys.executable,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "bivariate_source": str(bivariate_source),
    "bivariate_source_sha256": hashlib.sha256(bivariate_source.read_bytes()).hexdigest(),
    "probe": str(probe),
    "probe_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
    "limit_contract_probe": str(limit_contract_probe),
    "limit_contract_probe_sha256": hashlib.sha256(limit_contract_probe.read_bytes()).hexdigest(),
    "limit_original_probe_sha256": hashlib.sha256(limit_original_probe.read_bytes()).hexdigest(),
    "config": str(config),
    "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
    "runtime": runtime,
    "events": events,
    "static": static,
    "original_diagnostic_evidence": str(previous),
    "original_diagnostic_identities": identities,
    "original_test_events": original_events,
    "bivariate_original_separation_returns": bivariate_returns,
    "limitations": [
        "The failure uses a constructed Expr subclass whose _eval_subs returns a non-Expr Basic.",
        "Basic._eval_subs permits Basic | None, but Expr.subs promises Expr for Expr replacements; the custom hook violates the latter contract.",
        "The earlier limit subclasses likewise return Basic or LeadTermOnly for Expr substitutions, despite the Expr.subs promise.",
        "The bivariate failure uses a constructed Expr subclass whose custom expansion returns Basic, despite Expr.expand promising Expr.",
        "Other same-range member errors persist at both original sites; the Basic explanations are lost, not the entire warnings.",
        "SymPy warns that Mul with non-Expr arguments is deprecated; this behavior may change in a future SymPy version.",
        "The exact parent/commit evidence uses the selected-file scope; release and main are also checked in full-project snapshots.",
        "The shallow SymPy checkout needs an in-memory _version shim.",
    ],
}
output = here / "sympy-homogeneous-basic-audit.json"
output.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified two original-site failures with contract-conflicting custom hooks:", output)
