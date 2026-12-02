import hashlib
import json
import os
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SOURCE = ROOT / r"sympy\solvers\solveset.py"
SHAS = ("a28cce407", "e4967c79c", "a07bbdeae", "bd343ad2a", "b57fefae2", "2981f9f1c")
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in (2740, 2741)
}
assert set(records) == {2740, 2741}

env = dict(os.environ)
env.update(
    VIRTUAL_ENV=str(VENV),
    PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
    NODE_OPTIONS="--max-old-space-size=8192",
    PYTHONIOENCODING="utf-8",
    PYTHONDONTWRITEBYTECODE="1",
)
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)

output = {"source": str(SOURCE), "snapshots": {}, "controls": {}}
for sha in SHAS:
    if sha == "e4967c79c":
        path = HERE / "sympy-order-full-e4967c79c.json"
    else:
        path = Path(r"Q:\src\primer-cmp\full") / sha / "sympy.json"
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    assert payload["summary"]["filesAnalyzed"] == 1568
    targets = [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(SOURCE).casefold()
        and d["range"]["start"]["line"] == 4123
    ]
    old = sha in SHAS[:4]
    for identifier, record in records.items():
        hits = [
            d for d in targets
            if d["range"]["start"]["character"] == record["col"] - 1
            and d["message"] == record["old"]
        ]
        assert len(hits) == int(old), (sha, identifier, hits)
    remaining = [
        d for d in targets
        if d.get("rule") == "reportArgumentType" and 'parameter "iter2"' in d["message"]
    ]
    assert len(remaining) == 1 and '"Basic"' in remaining[0]["message"]
    output["snapshots"][sha] = {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "targets": targets,
    }

    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"),
        str(HERE / "sympy_nonlinsolve_zip_controls.py"),
    ]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr, (sha, process.returncode, process.stderr)
    control = json.loads(process.stdout)
    diagnostics = control["generalDiagnostics"]
    expected = [(13, "reportCallIssue"), (13, "reportArgumentType")] if old else []
    expected += [
        (13, "reportArgumentType"), (21, "reportCallIssue"), (21, "reportArgumentType")
    ]
    assert [(d["range"]["start"]["line"] + 1, d.get("rule")) for d in diagnostics] == expected
    assert 'parameter "iter2"' in diagnostics[-3]["message"]
    if old:
        assert diagnostics[1]["message"] == records[2741]["old"]
    output["controls"][sha] = {"command": command, "result": control}

for sha in ("a28cce407", "a07bbdeae", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    path = Path(r"Q:\src\primer-cmp\sweep") / sha / "sympy.json"
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    assert payload["summary"]["filesAnalyzed"] == 187
    targets = [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(SOURCE).casefold()
        and d["range"]["start"]["line"] == 4123
    ]
    for identifier, record in records.items():
        hits = [
            d for d in targets
            if d["range"]["start"]["character"] == record["col"] - 1
            and d["message"] == record["old"]
        ]
        assert len(hits) == int(sha == "a28cce407"), (sha, identifier, hits)
    output["snapshots"][sha]["sweep_targets"] = targets

output["runtime"] = json.loads((HERE / "sympy-nonlinsolve-zip-runtime.json").read_text(encoding="utf-8"))
runtime = output["runtime"]
assert runtime["pytest_exit_code"] == 0
assert runtime["source_sha256"] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
original_events = [e for e in runtime["events"] if e["case"] == "original_tests"]
assert original_events and all(
    sol["is_sympy_tuple"] and len(sol["pairs"]) == len(event["keys"])
    for event in original_events for sol in event["solutions"]
)
assert runtime["constructed"]["radical_and_free"]["type"].endswith(".FiniteSet")
assert runtime["constructed"]["radical_and_exponential"]["exception"] == "builtins.AttributeError"
output["runtime_script"] = str(HERE / "sympy_nonlinsolve_zip_runtime.py")
output["control_script_sha256"] = hashlib.sha256(
    (HERE / "sympy_nonlinsolve_zip_controls.py").read_bytes()
).hexdigest()
target = HERE / "sympy-nonlinsolve-zip-audit.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved full-project targets, sweep targets, controls and runtime:", target)
