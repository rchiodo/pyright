import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
base = Path(r"Q:\src\primer-cmp\base\projects")
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
projects = {
    "asynq": r"asynq\tools.py",
    "anyio": r"src\anyio\_backends\_asyncio.py",
    "scrapy": r"scrapy\extensions\feedexport.py",
    "dd-trace-py": r"tests\contrib\asyncio\test_context_switch.py",
    "pyodide": r"src\py\pyodide\webloop.py",
}
versions = ("a28cce407", "fe14a8e05", "1d83ed0d0", "2981f9f1c")
results = {}
for sha in versions:
    results[sha] = {}
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    for label, file in [*projects.items(), ("probe", here / "coroutine_protocol_remaining_probe.py")]:
        project = base / ("anyio" if label == "probe" else label)
        venv = base / ("_anyio_venv" if label == "probe" else f"_{label}_venv")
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
        source = file if label == "probe" else project / file
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--typeshedpath", str(snapshot / "typeshed"), str(source),
        ]
        process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
        assert process.returncode in (0, 1) and not process.stderr, (label, sha, process.returncode, process.stderr)
        payload = json.loads(process.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1
        name = f"coroutine-protocol-remaining-{label}-{sha}.json"
        (here / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][label] = {
            "command": command, "cwd": str(project), "virtual_environment": str(venv),
            "exit_code": process.returncode, "summary": payload["summary"], "output": name,
        }
        print(sha, label, payload["summary"]["errorCount"], flush=True)

python = base / r"_anyio_venv\Scripts\python.exe"
script = here / "coroutine_protocol_remaining_runtime.py"
command = [str(python), "-B", "-c", f"import runpy;runpy.run_path({str(script)!r},run_name='__main__')"]
process = subprocess.run(command, cwd=base / "anyio", capture_output=True, encoding="utf-8", timeout=30)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr)
results["runtime"] = {"command": command, "cwd": str(base / "anyio"), "observations": json.loads(process.stdout)}
(here / "coroutine-protocol-remaining-replay.json").write_text(
    json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
