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
source = here / "spark_kafka_minimal.py"
config = here / "spark-pandas-udf-minimal-config.json"
digest = hashlib.sha256(source.read_bytes()).hexdigest()
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
results = {"source": str(source), "source_sha256": digest, "builds": {}}
for sha in ("a28cce407", "361c8ffc3", "81d8253e1", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--typeshedpath", str(snapshot / "typeshed"), "--project", str(config), str(source),
    ]
    proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", capture_output=True, timeout=180)
    assert proc.returncode in (0, 1) and not proc.stderr, (sha, proc.returncode, proc.stderr)
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    diagnostics = payload["generalDiagnostics"]
    errors = [(d["range"]["start"]["line"] + 1, d.get("rule"), d["message"])
              for d in diagnostics if d["severity"] == "error"]
    invalid = (10, "reportCallIssue", 'No parameter named "nonexistent_timeout_ms"')
    expected = ([invalid] if sha in ("a28cce407", "361c8ffc3")
                else [(7, "reportCallIssue", 'No parameter named "api_version_auto_timeout_ms"'), invalid])
    assert errors == expected, (sha, errors)
    warnings = [(d["range"]["start"]["line"] + 1, d.get("rule"))
                for d in diagnostics if d["severity"] == "warning"]
    assert warnings == [(1, "reportMissingModuleSource")]
    results["builds"][sha] = {"command": command, "cwd": str(root), "exit_code": proc.returncode,
                               "summary": payload["summary"], "diagnostics": diagnostics}
    print(sha, [(d["range"]["start"]["line"] + 1, d.get("rule"), d["message"].splitlines()[0])
                for d in diagnostics], flush=True)
assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
(here / "spark-kafka-minimal-replay.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
