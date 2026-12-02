import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\dd-trace-py")
venv = project.parent / "_dd-trace-py_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv),
    "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
results = {}
for sha in ("a28cce407", "fe14a8e05", "1d83ed0d0", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    results[sha] = {}
    for label, source in (
        ("original", project / r"tests\appsec\integrations\fixtures\patch_sanitizers.py"),
        ("probe", here / "pymysql_compat_probe.py"),
    ):
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--typeshedpath", str(snapshot / "typeshed"), str(source),
        ]
        process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
        assert process.returncode in (0, 1) and not process.stderr, (label, sha, process.returncode, process.stderr)
        payload = json.loads(process.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1
        name = f"pymysql-compat-{label}-{sha}.json"
        (here / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][label] = {
            "command": command, "cwd": str(project), "virtual_environment": str(venv),
            "exit_code": process.returncode, "summary": payload["summary"], "output": name,
        }
        print(sha, label, payload["summary"]["errorCount"], flush=True)

results["runtime"] = {}
for version, directory in (("1.2.0", "pymysql_120"), ("1.2.1", "pymysql_121")):
    script = here / "pymysql_compat_runtime.py"
    command = [
        str(venv / r"Scripts\python.exe"), "-B", "-c",
        f"import runpy;runpy.run_path({str(script)!r},run_name='__main__')", str(here / directory),
    ]
    process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=30)
    assert process.returncode == 0 and not process.stderr, (version, process.returncode, process.stderr)
    observations = json.loads(process.stdout)
    assert observations["version"] == version
    results["runtime"][version] = {"command": command, "cwd": str(project), "observations": observations}
(here / "pymysql-compat-replay.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
