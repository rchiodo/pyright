import json
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = ROOT / r"homeassistant\util\__init__.py"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["file"].endswith(r"\homeassistant\util\__init__.py")
    and item["start"]["line"] in {177, 188}
    and item["kind"] == "changed"
]
assert len(records) == 2
results = []
for sha in ("a28cce407", "fe14a8e05", "1d83ed0d0", "2981f9f1c"):
    snapshot = SNAPSHOTS / sha
    module = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE),
        "-e",
        f"require({json.dumps(str(module))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(ROOT),
        "--typeshedpath",
        str(snapshot / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(SOURCE),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = []
    for record in records:
        found = [
            item
            for item in diagnostics
            if item["range"]["start"]["line"] + 1 == record["start"]["line"]
            and item["range"]["start"]["character"] + 1 == record["start"]["character"]
            and item.get("rule") == record["new_rule"]
            and item["message"] in (record["old_message"], record["new_message"])
        ]
        assert len(found) == 1, (sha, record["start"], found)
        matched.append(found[0])
    results.append({"snapshot": sha, "matched": matched})
    print(sha, [item["message"].splitlines()[-1].strip() for item in matched], flush=True)

runtime = json.loads((FILES / "homeassistant-throttle-runtime.json").read_text(encoding="utf-8"))
assert runtime["observed_lines"] == [177, 188]
output = FILES / "homeassistant-throttle-replay.json"
output.write_text(
    json.dumps(
        {
            "benchmark_records": records,
            "results": results,
            "runtime": runtime,
            "limitation": "The original file was analyzed, but runtime used an extracted class.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("saved:", output)
