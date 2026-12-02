import json
import os
from pathlib import Path
import subprocess


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\manticore")
source = project / "manticore" / "native" / "cpu" / "arm.py"
sources = [
    source,
    project / "manticore" / "native" / "cpu" / "bitwise.py",
    project / "tests" / "native" / "test_armv7_bitwise.py",
]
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
    script = (
        f"require({json.dumps(str(state / 'manticore_add_overlay.js'))})"
        f"({json.dumps(str(snapshot))}, {json.dumps(str(source))})"
    )
    command = [
        str(node),
        "-e",
        script,
        "--",
        "--outputjson",
        "--typeshedpath",
        str(snapshot / "typeshed"),
        "--pythonpath",
        str(venv / "Scripts" / "python.exe"),
        *(str(path) for path in sources),
    ]
    result = subprocess.run(command, cwd=project, env=environment, capture_output=True, encoding="utf-8")
    if result.returncode not in (0, 1):
        raise RuntimeError(f"Analyzer {sha} failed ({result.returncode}): {result.stderr}")
    assert "Instrumented the ARM addition in memory" in result.stderr, result.stderr
    payload = json.loads(result.stdout)
    assert payload["summary"]["filesAnalyzed"] == 3, payload["summary"]
    output = state / f"manticore_add_overlay-{sha}.json"
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(sha, payload["summary"], flush=True)
