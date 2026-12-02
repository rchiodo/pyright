from collections import Counter
import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")
versions = (
    "a28cce407-a28cce407",
    "361c8ffc3-361c8ffc3",
    "81d8253e1-81d8253e1",
    "2981f9f1c-2981f9f1c",
)


def key(diagnostic):
    return (
        diagnostic["range"]["start"]["line"],
        diagnostic["range"]["start"]["character"],
        diagnostic["range"]["end"]["line"],
        diagnostic["range"]["end"]["character"],
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"],
    )


results = {}
for project, venv_name in (
    ("trio", "_trio_venv"),
    ("mongo", "_mongo-python-driver_venv"),
    ("pyodide", "_pyodide_venv"),
    ("probe", "_trio_venv"),
    ("trio-probe", "_trio_venv"),
):
    saved = json.loads((other / f"socket-getaddrinfo-{project}-static.json").read_text(encoding="utf-8"))
    env = dict(os.environ)
    env.update({
        "VIRTUAL_ENV": str(projects / venv_name),
        "PATH": str(projects / venv_name / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    for relative, snapshots in saved.items():
        replay_versions = versions + (
            ("361c8ffc3-81d8253e1", "81d8253e1-361c8ffc3") if project == "probe" else ()
        )
        for version in replay_versions:
            expected = snapshots[version]
            command = expected["command"]
            run = subprocess.run(command, cwd=expected["cwd"], env=env, encoding="utf-8",
                                 capture_output=True, timeout=300)
            assert run.returncode in (0, 1) and not run.stderr, (project, relative, version, run.stderr)
            output = json.loads(run.stdout)
            actual = Counter(key(d) for d in output["generalDiagnostics"])
            reference = Counter(key(d) for d in expected["diagnostics"])
            assert actual == reference, (project, relative, version, actual - reference, reference - actual)
            if project in ("trio", "mongo", "pyodide"):
                assert expected["matches_cached_sweep"], (project, relative, version)
            result_key = f"{project}|{relative}|{version}"
            results[result_key] = {
                "command": command, "cwd": expected["cwd"], "exit_code": run.returncode,
                "summary": output["summary"], "matches_handoff_multiset": True,
                "matches_cached_sweep": expected["matches_cached_sweep"],
                "diagnostics": output["generalDiagnostics"],
            }
            print(result_key, len(output["generalDiagnostics"]), flush=True)

assert len(results) == 30
path = here / "socket-handoff-independent-replay.json"
path.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Independently reproduced all 30 original, probe, and reciprocal-typeshed diagnostic multisets.")
