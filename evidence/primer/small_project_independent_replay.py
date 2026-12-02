from collections import Counter
import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")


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


result = {}
for name, venv in (("pygithub", "_PyGithub_venv"), ("pylint", "_pylint_venv"), ("pytest", "_pytest_venv")):
    data = json.loads((other / f"small-{name}-static.json").read_text(encoding="utf-8"))
    env = dict(os.environ)
    env.update({
        "VIRTUAL_ENV": str(projects / venv),
        "PATH": str(projects / venv / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    for kind, versions in data.items():
        for version, saved in versions.items():
            run = subprocess.run(saved["command"], cwd=saved["cwd"], env=env, encoding="utf-8",
                                 capture_output=True, timeout=300)
            assert run.returncode in (0, 1) and not run.stderr, (name, kind, version, run.stderr)
            output = json.loads(run.stdout)
            actual = Counter(map(key, output["generalDiagnostics"]))
            reference = Counter(map(key, saved["diagnostics"]))
            assert actual == reference, (name, kind, version, actual - reference, reference - actual)
            if kind == "original":
                assert saved["matches_cached_sweep"], (name, version)
            result[f"{name}|{kind}|{version}"] = {
                "command": saved["command"], "cwd": saved["cwd"], "exit_code": run.returncode,
                "summary": output["summary"], "matches_handoff_multiset": True,
                "matches_cached_sweep": saved["matches_cached_sweep"],
                "diagnostics": output["generalDiagnostics"],
            }
            print(name, kind, version, len(output["generalDiagnostics"]), flush=True)

assert len(result) == 22
(here / "small-project-independent-replay.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Independently reproduced all 22 selected-file and probe diagnostic multisets.")
