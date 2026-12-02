import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")
root = projects / "pylint"
venv = projects / "_pylint_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
result = {}
for sha in ("a28cce407", "e55d93481", "e6d4bda98", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
               "--project", str(other / "small_pylint_config.json"), "--typeshedpath", str(snapshot / "typeshed"),
               str(here / "small_pylint_node_probe.py")]
    run = subprocess.run(command, cwd=root, env=env, encoding="utf-8", capture_output=True, timeout=300)
    assert run.returncode in (0, 1) and not run.stderr, (sha, run.stderr)
    data = json.loads(run.stdout)
    result[sha] = {"command": command, "cwd": str(root), "exit": run.returncode,
                   "diagnostics": data["generalDiagnostics"]}
    print(sha, data["summary"], flush=True)
(here / "small-pylint-node-replay.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
