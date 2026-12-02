import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
project = Path(r"Q:\src\primer-cmp\base\projects\cki-lib")
venv = project.parent / "_cki-lib_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
outputs = {}
for analyzer, stubs in (
    ("a28cce407", "a28cce407"), ("361c8ffc3", "361c8ffc3"),
    ("81d8253e1", "81d8253e1"), ("2981f9f1c", "2981f9f1c"),
    ("361c8ffc3", "81d8253e1"), ("81d8253e1", "361c8ffc3"),
):
    entry = snapshots / analyzer / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--project", str(other / "cki_config.json"),
        "--typeshedpath", str(snapshots / stubs / "typeshed"), str(here / "cki_route_minimal.py"),
    ]
    run = subprocess.run(command, cwd=project, env=env, encoding="utf-8", capture_output=True, timeout=300)
    assert run.returncode in (0, 1) and not run.stderr, (analyzer, stubs, run.returncode, run.stderr)
    payload = json.loads(run.stdout)
    errors = [d for d in payload["generalDiagnostics"] if d["severity"] == "error"]
    expected = stubs in ("81d8253e1", "2981f9f1c")
    assert len(errors) == int(expected), (analyzer, stubs, errors)
    assert all(d.get("rule") == "reportArgumentType" and d["range"]["start"]["line"] == 8 for d in errors)
    outputs[f"{analyzer}-{stubs}"] = {
        "command": command, "cwd": str(project), "exit_code": run.returncode, "result": payload,
    }
    print(analyzer, stubs, "argument warnings:", len(errors), flush=True)
(here / "cki-route-minimal-replay.json").write_text(
    json.dumps(outputs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Verified minimal cki route warning and reciprocal typeshed swaps.")
