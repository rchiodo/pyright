import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
base = Path(r"Q:\src\primer-cmp\base\projects")
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
project_files = {
    "anyio": [
        r"src\anyio\_backends\_trio.py",
        r"src\anyio\_core\_typedattr.py",
        r"src\anyio\itertools.py",
    ],
    "mypy": [r"mypy\test\teststubgen.py"],
    "werkzeug": [r"tests\test_local.py"],
    "manticore": [r"manticore\core\parser\parser.py"],
    "dd-trace-py": [r"ddtrace\appsec\_iast\_taint_utils.py"],
    "ibis": [r"ibis\common\graph.py"],
    "openlibrary": [r"openlibrary\plugins\openlibrary\contribute.py"],
}
versions = ("a28cce407", "361c8ffc3", "81d8253e1", "2981f9f1c")
results = {}
for sha in versions:
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    results[sha] = {}
    for project, files in project_files.items():
        cwd = base / project
        venv = base / f"_{project}_venv"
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
        sources = [cwd / file for file in files]
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
            *(str(source) for source in sources),
        ]
        process = subprocess.run(command, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=900)
        assert process.returncode in (0, 1) and not process.stderr, (project, sha, process.returncode, process.stderr)
        output = json.loads(process.stdout)
        assert output["summary"]["filesAnalyzed"] == len(sources), (project, sha, output["summary"])
        name = f"typeshed-sentinel-reversed-{project}-{sha}.json"
        (here / name).write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][project] = {
            "command": command, "cwd": str(cwd), "virtual_environment": str(venv),
            "exit_code": process.returncode, "summary": output["summary"], "output": name,
        }
        print(sha, project, output["summary"]["errorCount"], flush=True)

    project = "anyio-probe"
    cwd = base / "anyio"
    venv = base / "_anyio_venv"
    env = dict(os.environ)
    env.update({
        "VIRTUAL_ENV": str(venv),
        "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192",
    })
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    command = [
        str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
        str(here / "typeshed_sentinel_reversed_probe.py"),
    ]
    process = subprocess.run(command, cwd=cwd, env=env, capture_output=True, encoding="utf-8", timeout=900)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.returncode, process.stderr)
    output = json.loads(process.stdout)
    assert output["summary"]["filesAnalyzed"] == 1
    name = f"typeshed-sentinel-reversed-probe-{sha}.json"
    (here / name).write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    results[sha][project] = {
        "command": command, "cwd": str(cwd), "virtual_environment": str(venv),
        "exit_code": process.returncode, "summary": output["summary"], "output": name,
    }
    print(sha, project, output["summary"]["errorCount"], flush=True)

(here / "typeshed-sentinel-reversed-replay.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
