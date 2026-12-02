import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\sympy"
VENV = PROJECT.parent / "_sympy_venv"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SOURCE = HERE / "sympy_product_messages_controls.py"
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
results = {}
for revision in ("a28cce407", "e4967c79c", "a07bbdeae", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = ROOT / "bis" / "packages" / "snap" / revision
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--project", str(PROJECT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(SOURCE),
    ]
    process = subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr
    output = json.loads(process.stdout)
    errors = [d for d in output["generalDiagnostics"] if d["severity"] == "error"]
    assert [(d["range"]["start"]["line"] + 1, d.get("rule")) for d in errors] == [
        (6, "reportOperatorIssue"), (7, "reportOperatorIssue"),
        (8, "reportOperatorIssue"), (9, "reportOperatorIssue"),
    ]
    results[revision] = {"command": command, "exit_code": process.returncode, "stderr": process.stderr, "output": output}
(HERE / "sympy-product-messages-controls-replay.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Six snapshots retain all four invalid Product operand controls.")
