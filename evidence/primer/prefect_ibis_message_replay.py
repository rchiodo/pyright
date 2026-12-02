"""Replay coroutine and iterable message controls on pinned snapshots."""

import json
import os
from pathlib import Path
import shutil
import subprocess


here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp")
probe = here / "prefect_ibis_message_probe.py"
sources = probe.read_text(encoding="utf-8").splitlines()
markers = {
    name: next(i for i, line in enumerate(sources) if f"# {name}" in line)
    for name in ("PATH_BAD", "BINARY_BAD", "STRING_BAD", "PATH_GOOD", "JOIN_BAD", "JOIN_GOOD")
}
node = shutil.which("node")
assert node
python = root / r"base\projects\_prefect_venv\Scripts\python.exe"
assert python.is_file()
env = os.environ.copy()
env.update({
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONIOENCODING": "utf-8",
    "NODE_OPTIONS": "--max-old-space-size=8192",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
versions = ("a28cce407", "fe14a8e05", "1d83ed0d0", "bcdd89225", "3c6d80ab9", "2981f9f1c")
results = {}
for sha in versions:
    snapshot = root / "bis" / "packages" / "snap" / sha
    env["PYRIGHT_ENTRY"] = str(snapshot / r"out\packages\pyright-internal\src\pyright.js")
    command = [
        node, "-e", "require(process.env.PYRIGHT_ENTRY).main()", "--",
        "--outputjson", "--pythonversion", "3.11", "--pythonplatform", "Linux",
        "--typeshedpath", str(snapshot / "typeshed"), str(probe),
    ]
    proc = subprocess.run(command, cwd=here, env=env, capture_output=True, timeout=180)
    stderr = proc.stderr.decode("utf-8", "replace")
    assert proc.returncode in (0, 1) and not stderr, (sha, proc.returncode, stderr)
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    (here / f"prefect-ibis-message-probe-{sha}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    by_marker = {
        marker: [
            d for d in payload["generalDiagnostics"]
            if d["range"]["start"]["line"] == line and d["severity"] == "error"
        ]
        for marker, line in markers.items()
    }
    results[sha] = {
        "command": command, "cwd": str(here), "exit_code": proc.returncode,
        "stderr": stderr, "summary": payload["summary"], "by_marker": by_marker,
    }
    print(sha, {name: len(items) for name, items in by_marker.items()}, flush=True)

runtime = subprocess.run([str(python), str(probe)], cwd=here, env=env, capture_output=True, timeout=30)
version = subprocess.check_output([str(python), "--version"], env=env).decode("utf-8").strip()
assert runtime.returncode == 0, (runtime.stdout, runtime.stderr)
results["runtime"] = {
    "command": [str(python), str(probe)], "cwd": str(here), "python": version,
    "exit_code": runtime.returncode, "stdout": runtime.stdout.decode("utf-8", "replace"),
    "stderr": runtime.stderr.decode("utf-8", "replace"),
}
(here / "prefect-ibis-message-replay.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(results["runtime"], flush=True)
