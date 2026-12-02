import json
import os
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\scikit-learn"
VENV = PROJECT.parent / "_scikit-learn_venv"
SNAPSHOTS = ROOT / r"bis\packages\snap"
CONFIG = HERE / "sklearn-target-transform-minimal-config.json"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
env = dict(os.environ, VIRTUAL_ENV=str(VENV), PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
           NODE_OPTIONS="--max-old-space-size=8192", PYTHONIOENCODING="utf-8")
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)

result = {}
for revision in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = SNAPSHOTS / revision
    cli = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [str(NODE), "-e", f"require({json.dumps(str(cli))}).main()", "--",
               "--project", str(CONFIG), "--outputjson", "--typeshedpath", str(snapshot / "typeshed")]
    process = subprocess.run(command, cwd=PROJECT, env=env, encoding="utf-8", capture_output=True, timeout=600)
    assert process.returncode in (0, 1) and not process.stderr
    data = json.loads(process.stdout)
    assert data["summary"]["filesAnalyzed"] == 1
    result[revision] = {"command": command, "result": data}
    print(revision, [(d["range"]["start"]["line"] + 1, d.get("rule", "info"), d["message"].splitlines()[0])
                     for d in data["generalDiagnostics"]], flush=True)

(HERE / "sklearn-target-transform-minimal-replay.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
