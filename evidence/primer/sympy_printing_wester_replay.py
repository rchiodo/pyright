import json
import os
from pathlib import Path
import subprocess
import sys


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
targets = {
    "printing": project / "sympy" / "printing" / "str.py",
    "wester": project / "sympy" / "utilities" / "tests" / "test_wester.py",
    "wester-probe": state / "sympy_wester_type_probe.py",
    "wester-narrow-probe": state / "sympy_wester_narrow_probe.py",
}
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
venv = project.parent / "_sympy_venv"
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
selected = sys.argv[1:] or list(targets)
assert set(selected) <= set(targets), selected
commands_path = state / "sympy-printing-wester-replay-commands.json"
outputs = json.loads(commands_path.read_text(encoding="utf-8")) if commands_path.exists() else {}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    outputs.setdefault(sha, {})
    for label in selected:
        target = targets[label]
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
            "--project", str(state / "sympy_index_pyrightconfig.json"),
            "--typeshedpath", str(snapshot / "typeshed"), str(target),
        ]
        result = subprocess.run(command, cwd=project, env=environment, capture_output=True, encoding="utf-8")
        if result.returncode not in (0, 1) or result.stderr:
            raise RuntimeError(f"{sha} {label} failed ({result.returncode}): {result.stderr}")
        payload = json.loads(result.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1, (sha, label, payload["summary"])
        output = state / f"sympy-{label}-selected-{sha}.json"
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        outputs[sha][label] = {"command": command, "returncode": result.returncode}
        print(sha, label, payload["summary"], flush=True)
commands_path.write_text(json.dumps(outputs, indent=2) + "\n", encoding="utf-8")
