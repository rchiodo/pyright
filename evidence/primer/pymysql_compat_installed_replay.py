import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\dd-trace-py")
venv = project.parent / "_dd-trace-py_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
python = venv / r"Scripts\python.exe"
results = {}
for sha in ("a28cce407", "fe14a8e05", "1d83ed0d0", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    results[sha] = {}
    for version, directory in (("1.2.0", "pymysql_120"), ("1.2.1", "pymysql_121")):
        env = dict(os.environ)
        env.update({
            "VIRTUAL_ENV": str(venv),
            "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
            "PYTHONPATH": str(here / directory),
            "NODE_OPTIONS": "--max-old-space-size=8192",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        env.pop("PYTHONHOME", None)
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--pythonpath", str(python), "--typeshedpath", str(snapshot / "typeshed"),
            str(here / "pymysql_compat_probe.py"),
        ]
        process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=60)
        assert process.returncode == 1 and not process.stderr, (version, sha, process.returncode, process.stderr)
        payload = json.loads(process.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1
        name = f"pymysql-compat-installed-{version}-{sha}.json"
        (here / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][version] = {
            "command": command, "cwd": str(project), "pythonpath": env["PYTHONPATH"],
            "exit_code": process.returncode, "summary": payload["summary"], "output": name,
        }
        print(sha, version, payload["summary"], flush=True)
(here / "pymysql-compat-installed-replay.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
