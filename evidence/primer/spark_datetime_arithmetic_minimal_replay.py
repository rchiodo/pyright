import hashlib
import json
import os
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp\base\projects\spark")
venv = root.parent / "_spark_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
source = here / "spark_datetime_arithmetic_minimal.py"
digest = hashlib.sha256(source.read_bytes()).hexdigest()
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
result = {"source": str(source), "source_sha256": digest, "builds": {}}
for sha in ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--typeshedpath", str(snapshot / "typeshed"), "--project", str(root), str(source),
    ]
    proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", errors="replace",
                          capture_output=True, timeout=180)
    assert proc.returncode in (0, 1) and not proc.stderr, (sha, proc.returncode, proc.stderr)
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    diagnostics = payload["generalDiagnostics"]
    errors = [d for d in diagnostics if d["severity"] == "error"]
    actual = {(d["range"]["start"]["line"] + 1, d.get("rule")) for d in errors}
    expected = {(11, "reportOperatorIssue")} if sha != "e4967c79c" else set()
    if sha in ("a07bbdeae", "2981f9f1c"):
        expected |= {(line, "reportOperatorIssue") for line in (18, 19, 20)}
    assert actual == expected, (sha, actual, expected)
    infos = {d["message"] for d in diagnostics if d["severity"] == "information"}
    assert 'Type of "typed // unit" is "Series[int]"' in infos
    assert f'Type of "dates_left" is "{"Series[date]" if sha in ("a07bbdeae", "2981f9f1c") else "Any"}"' in infos
    result["builds"][sha] = {"command": command, "cwd": str(root), "exit": proc.returncode,
                             "summary": payload["summary"], "diagnostics": diagnostics}
    print(sha, "minimal reproduced", sorted(actual), flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
(here / "spark-datetime-arithmetic-minimal-replay.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
