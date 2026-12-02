import hashlib
import json
import os
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\sympy"
VENV = PROJECT.parent / "_sympy_venv"
SNAPSHOT = ROOT / r"bis\packages\snap\e4967c79c"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
IDS = {1569, 1575, 1576, 1591, 2806, 2807, 2855}
records = [item for item in json.loads((HERE / "verification.json").read_bytes()) if item["id"] in IDS]
assert {item["id"] for item in records} == IDS
env = dict(os.environ, VIRTUAL_ENV=str(VENV), PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
           NODE_OPTIONS="--max-old-space-size=8192", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
module = SNAPSHOT / r"out\packages\pyright-internal\src\pyright.js"
command = [str(NODE), "-e", f"require({json.dumps(str(module))}).main()", "--", "--outputjson",
           "--typeshedpath", str(SNAPSHOT / "typeshed")]
process = subprocess.run(command, cwd=PROJECT, env=env, encoding="utf-8", capture_output=True, timeout=1800)
assert process.returncode == 1 and not process.stderr
data = json.loads(process.stdout)
assert data["summary"]["filesAnalyzed"] == 1568
targets = {}
for record in records:
    hits = [item for item in data["generalDiagnostics"]
            if item["file"].replace("\\", "/").casefold().endswith(record["file"].casefold())
            and item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
            and item.get("rule") in ("reportArgumentType", "reportOperatorIssue",
                                      "reportIncompatibleMethodOverride")]
    assert len(hits) == 1, (record["id"], hits)
    state = "old" if hits[0]["message"] == record["old"] else "new" if hits[0]["message"] == record["new"] else "other"
    targets[str(record["id"])] = {"state": state, "diagnostic": hits[0]}
raw = HERE / "sympy-order-full-e4967c79c.json"
raw.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
result = {
    "revision": "e4967c79c05c7823f226893208d0324f0c1accd8", "command": command, "cwd": str(PROJECT),
    "exit_code": process.returncode, "stderr": process.stderr, "files_analyzed": 1568,
    "raw_output": str(raw), "sha256": hashlib.sha256(raw.read_bytes()).hexdigest(), "targets": targets,
}
(HERE / "sympy-order-full-parent-replay.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                          encoding="utf-8")
print("Exact full-project parent states:", {key: value["state"] for key, value in targets.items()})
