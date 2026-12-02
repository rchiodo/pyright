import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\pip"
VENV = PROJECT.parent / "_pip_venv"
SNAPSHOT = ROOT / r"bis\packages\snap\e4967c79c"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
records = json.loads((HERE / "diags.json").read_text(encoding="utf-8"))
files = sorted({item["file"].replace("/", "\\") for item in records if item["proj"] == "pip"})
assert len(files) == 10
entry = SNAPSHOT / r"out\packages\pyright-internal\src\pyright.js"
command = [
    str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
    "--typeshedpath", str(SNAPSHOT / "typeshed"), *files,
]
env = dict(os.environ)
env.update(
    VIRTUAL_ENV=str(VENV),
    PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
    NODE_OPTIONS="--max-old-space-size=8192",
    PYTHONIOENCODING="utf-8",
)
env.pop("PYTHONHOME", None)
process = subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, encoding="utf-8", timeout=180)
assert process.returncode == 1 and not process.stderr, (process.returncode, process.stderr)
output = json.loads(process.stdout)
assert output["summary"]["filesAnalyzed"] == 10
record = json.loads((HERE / "verification.json").read_text(encoding="utf-8"))[19]
matches = [
    diagnostic
    for diagnostic in output["generalDiagnostics"]
    if diagnostic["file"].replace("\\", "/").casefold().endswith("/" + record["file"].casefold())
    and diagnostic["range"]["start"]["line"] + 1 == record["line"]
    and diagnostic["range"]["start"]["character"] + 1 == record["col"]
    and diagnostic["message"] == record["old"]
]
assert len(matches) == 1
(HERE / "pip-profiling-regex-parent.json").write_text(json.dumps({
    "command": command, "cwd": str(PROJECT), "exit_code": process.returncode,
    "stderr": process.stderr, "output": output,
}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Exact parent reproduces the old pip message in the 10-file sweep.")
