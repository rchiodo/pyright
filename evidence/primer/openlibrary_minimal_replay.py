import ast
import json
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
source = here / "openlibrary_guard_minimal.py"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
versions = ("a28cce407", "1d83ed0d0", "e73e6c209", "2981f9f1c")
env = dict(os.environ)
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
tree = ast.parse(source.read_text(encoding="utf-8"))
read_lines = {}
for function in (x for x in tree.body if isinstance(x, ast.FunctionDef)):
    target = next(
        (node.lineno for node in ast.walk(function) if isinstance(node, ast.Return)
         and isinstance(node.value, ast.Subscript)), None
    )
    if target is not None:
        read_lines[function.name] = target
assert set(read_lines) == {"guarded", "implicit_contains", "explicit_contains", "implicit_getitem", "explicit_getitem"}
out = {"source": str(source), "read_lines": read_lines, "builds": {}}
for sha in versions:
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--typeshedpath", str(snapshot / "typeshed"), str(source),
    ]
    proc = subprocess.run(command, cwd=here, env=env, encoding="utf-8", capture_output=True, timeout=180)
    assert proc.returncode == 1 and not proc.stderr, (sha, proc.returncode, proc.stderr)
    diagnostics = json.loads(proc.stdout)["generalDiagnostics"]
    errors = [d for d in diagnostics if d["severity"] == "error"]
    expected = set(read_lines.values()) if sha in versions[:2] else {
        read_lines["explicit_contains"], read_lines["explicit_getitem"]
    }
    assert {d["range"]["start"]["line"] + 1 for d in errors} == expected, (sha, errors)
    assert all(d.get("rule") == "reportTypedDictNotRequiredAccess" for d in errors)
    out["builds"][sha] = {"command": command, "exit": proc.returncode, "diagnostics": diagnostics}
runtime = subprocess.run([sys.executable, str(source)], cwd=here, env=env, encoding="utf-8", capture_output=True)
assert runtime.returncode == 0 and not runtime.stderr, (runtime.returncode, runtime.stderr)
assert runtime.stdout.splitlines() == [
    f"{name} KeyError 'birth'" for name in
    ("implicit_contains", "explicit_contains", "implicit_getitem", "explicit_getitem")
]
out["runtime"] = {"command": [sys.executable, str(source)], "exit": runtime.returncode, "stdout": runtime.stdout}
(here / "openlibrary-minimal-replay.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("Minimal implicit/explicit controls and runtime failures verified.")
