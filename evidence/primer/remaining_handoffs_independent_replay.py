from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")
mode = sys.argv[1]


def key(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        diagnostic["file"].replace("/", "\\").lower(),
        a["line"], a["character"], b["line"], b["character"],
        diagnostic["severity"], diagnostic.get("rule"), diagnostic["message"],
    )


if mode == "cki":
    cases = []
    for name in ("cki", "cki-probe", "cki-literals", "cki-literals-probe"):
        saved = json.loads((other / f"socket-getaddrinfo-{name}-static.json").read_text(encoding="utf-8"))
        for relative, versions in saved.items():
            for version, snapshot in versions.items():
                cases.append((f"{name}|{relative}|{version}", snapshot, snapshot["diagnostics"]))
    venv = projects / "_cki-lib_venv"
elif mode in ("manticore", "jax"):
    name = "manticore-pstats" if mode == "manticore" else "jax-protocol-detail"
    saved = json.loads((other / f"{name}-static.json").read_text(encoding="utf-8"))
    cases = [
        (f"{name}|{sha}", snapshot, snapshot["result"]["generalDiagnostics"])
        for sha, snapshot in saved["runs"].items()
    ]
    venv = projects / ("_manticore_venv" if mode == "manticore" else "_jax_venv")
else:
    raise ValueError(mode)

env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
result = {}
for label, snapshot, expected in cases:
    command = snapshot["command"]
    run = subprocess.run(command, cwd=snapshot["cwd"], env=env, encoding="utf-8",
                         capture_output=True, timeout=300)
    assert run.returncode in (0, 1) and not run.stderr, (label, run.returncode, run.stderr)
    output = json.loads(run.stdout)
    actual = output["generalDiagnostics"]
    assert Counter(map(key, actual)) == Counter(map(key, expected)), label
    result[label] = {
        "command": command, "cwd": snapshot["cwd"], "exit_code": run.returncode,
        "summary": output["summary"], "matches_handoff_multiset": True,
        "matches_cached_sweep": snapshot["matches_cached_sweep"], "diagnostics": actual,
    }
    print(label, len(actual), flush=True)

expected_count = {"cki": 22, "manticore": 4, "jax": 4}[mode]
assert len(result) == expected_count, (mode, len(result))
path = here / f"{mode}-handoff-independent-replay.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Independently reproduced", len(result), mode, "diagnostic multisets.")
