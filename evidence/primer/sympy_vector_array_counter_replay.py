import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
venv = root.parent / "_sympy_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
config = other / "sympy_index_pyrightconfig.json"
source = here / "sympy_vector_array_countercontrols.py"
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
result = {}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--project", str(config), "--typeshedpath", str(snapshot / "typeshed"), str(source),
    ]
    run = subprocess.run(command, cwd=root, env=env, encoding="utf-8", capture_output=True, timeout=300)
    assert run.returncode in (0, 1) and not run.stderr, (sha, run.returncode, run.stderr)
    output = json.loads(run.stdout)
    result[sha] = {"command": command, "cwd": str(root), "exit": run.returncode,
                   "summary": output["summary"], "diagnostics": output["generalDiagnostics"]}
    print(sha, output["summary"]["errorCount"], flush=True)
(here / "sympy-vector-array-counter-replay.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
