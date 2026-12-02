import json
import os
from pathlib import Path
import subprocess


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\manticore")
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
venv = project.parent / "_manticore_venv"
environment = dict(os.environ)
environment.update(
    {
        "VIRTUAL_ENV": str(venv),
        "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192",
        "PYTHONIOENCODING": "utf-8",
    }
)
environment.pop("PYTHONHOME", None)
environment.pop("PYTHONPATH", None)
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = snapshots / sha
    pyright = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    command = [
        str(node),
        "-e",
        f"require({json.dumps(str(pyright))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(state / "manticore_add_probe.json"),
        "--typeshedpath",
        str(snapshot / "typeshed"),
        "--pythonpath",
        str(venv / "Scripts" / "python.exe"),
    ]
    result = subprocess.run(command, cwd=state, env=environment, capture_output=True, encoding="utf-8")
    if result.returncode not in (0, 1):
        raise RuntimeError(f"Analyzer {sha} failed ({result.returncode}): {result.stderr}")
    payload = json.loads(result.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1, payload["summary"]
    output = state / f"manticore_add_probe-{sha}.json"
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(sha, payload["summary"], flush=True)
