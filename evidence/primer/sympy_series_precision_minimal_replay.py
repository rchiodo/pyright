import hashlib
import json
import os
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SOURCE = HERE / "sympy_series_precision_minimal.py"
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
output = {"source": str(SOURCE), "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(), "builds": {}}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(SOURCE),
    ]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.returncode, process.stderr)
    payload = json.loads(process.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    output["builds"][sha] = {"command": command, "exit_code": process.returncode, "result": payload}
    print(sha, [(d.get("rule"), d["message"]) for d in payload["generalDiagnostics"]], flush=True)

command = [
    str(VENV / "Scripts" / "python.exe"), "-B", "-c",
    "import runpy,sys,types; "
    f"sys.path.insert(0,{str(ROOT)!r}); "
    "v=types.ModuleType('sympy._version'); v.__version__='0+primer'; v.__commit_id__=None; "
    "sys.modules['sympy._version']=v; "
    f"d=runpy.run_path({str(SOURCE)!r}); "
    "assert isinstance(d['value'],d['Expr']); assert isinstance(d['value'].free_symbols,set); "
    "print(type(d['value']).__name__,sorted(map(str,d['value'].free_symbols)))",
]
process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr)
output["runtime"] = {"command": command, "stdout": process.stdout, "stderr": process.stderr}
target = HERE / "sympy-series-precision-minimal-replay.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
