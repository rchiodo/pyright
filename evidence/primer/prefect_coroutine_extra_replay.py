import json
import os
from pathlib import Path
import subprocess
import sys


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\prefect")
venv = project.parent / "_prefect_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
files = [
    r"src\integrations\prefect-dbt\prefect_dbt\core\_hooks.py",
    r"src\integrations\prefect-dbt\prefect_dbt\core\_orchestrator.py",
    r"src\prefect\flow_engine.py",
    r"src\prefect\flows.py",
    r"src\prefect\task_engine.py",
    r"src\prefect\tasks.py",
]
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
probe_only = "--probe-only" in sys.argv
results_path = here / "prefect-coroutine-extra-replay.json"
results = json.loads(results_path.read_text(encoding="utf-8")) if probe_only else {}
for sha in ("a28cce407", "fe14a8e05", "1d83ed0d0", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    if not probe_only:
        results[sha] = {}
    for label, sources in (
        ("original", [project / file for file in files]),
        ("probe", [here / "prefect_coroutine_extra_probe.py"]),
        ("minimal", [here / "prefect_overload_detail_repro.py"]),
    ):
        if probe_only and label == "original":
            continue
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--typeshedpath", str(snapshot / "typeshed"), *(str(source) for source in sources),
        ]
        process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
        assert process.returncode in (0, 1) and not process.stderr, (label, sha, process.returncode, process.stderr)
        payload = json.loads(process.stdout)
        assert payload["summary"]["filesAnalyzed"] == len(sources)
        name = f"prefect-coroutine-extra-{label}-{sha}.json"
        (here / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][label] = {
            "command": command, "cwd": str(project), "virtual_environment": str(venv),
            "exit_code": process.returncode, "summary": payload["summary"], "output": name,
        }
        print(sha, label, payload["summary"], flush=True)

python = venv / r"Scripts\python.exe"
script = here / "prefect_coroutine_extra_runtime.py"
runtime_command = [str(python), "-B", "-c", f"import runpy;runpy.run_path({str(script)!r},run_name='__main__')"]
process = subprocess.run(runtime_command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=30)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr)
results["runtime"] = {
    "command": runtime_command, "cwd": str(project), "exit_code": process.returncode,
    "observations": json.loads(process.stdout),
}
results_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
