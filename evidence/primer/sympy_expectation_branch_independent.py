import hashlib
import json
import os
import subprocess
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
venv = root.parent / "_sympy_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
config = other / "sympy_index_pyrightconfig.json"
probe = other / "sympy_expectation_branch_probe.py"
source = root / "sympy" / "stats" / "tests" / "test_symbolic_multivariate.py"
coordinator = json.loads((other / "sympy-expectation-branch-audit.json").read_text(encoding="utf-8"))
hashes = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in (probe, source, config)}
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
result = {"ids": list(range(3367, 3372)), "hashes": hashes, "versions": {}}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--project", str(config), "--typeshedpath", str(snapshot / "typeshed"), str(probe),
    ]
    proc = subprocess.run(
        command, cwd=root, env=env, encoding="utf-8", errors="replace", capture_output=True, timeout=300
    )
    assert proc.returncode in (0, 1) and not proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["generalDiagnostics"] == coordinator["static"][sha]["diagnostics"]
    errors = {
        (d["range"]["start"]["line"] + 1, d.get("rule"))
        for d in payload["generalDiagnostics"] if d["severity"] == "error"
    }
    expected = set() if sha in ("a28cce407", "bd343ad2a") else {
        (line, "reportAttributeAccessIssue") for line in (10, 11, 12, 16, 20, 24, 25, 26, 30)
    }
    assert errors == expected, (sha, errors, expected)
    result["versions"][sha] = {
        "command": command, "cwd": str(root), "exit": proc.returncode,
        "summary": payload["summary"], "diagnostics": payload["generalDiagnostics"],
        "matches_coordinator_complete_multiset": True,
    }
    print(sha, "all nine witness/control diagnostics matched", flush=True)
assert hashes == {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in (probe, source, config)}
(here / "sympy-expectation-branch-independent-static.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
