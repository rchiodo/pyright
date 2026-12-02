import json
import subprocess
from collections import Counter
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")


def record_key(record, version):
    return (
        record["file"].casefold(),
        record["start"]["line"],
        record["start"]["character"],
        record["end"]["line"],
        record["end"]["character"],
        record[f"{version}_rule"],
        record[f"{version}_message"],
    )


def diagnostic_key(diagnostic):
    start = diagnostic["range"]["start"]
    end = diagnostic["range"]["end"]
    return (
        diagnostic["file"].casefold(),
        start["line"] + 1,
        start["character"] + 1,
        end["line"] + 1,
        end["character"] + 1,
        diagnostic.get("rule"),
        diagnostic["message"],
    )


audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["kind"] == "changed"
    and (
        (item["file"].endswith(r"\alexa\capabilities.py") and item["start"]["line"] == 1442)
        or (item["file"].endswith(r"\universal\media_player.py") and item["start"]["line"] in {318, 341})
        or (item["file"].endswith(r"\nexia\number.py") and item["start"]["line"] in {58, 59})
    )
]
assert len(records) == 6
paths = sorted({record["file"] for record in records})
assert len(paths) == 3
results = []
for sha, version in (("a28cce407", "old"), ("2981f9f1c", "new")):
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
        *paths,
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    expected = Counter(record_key(record, version) for record in records)
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [item for item in diagnostics if diagnostic_key(item) in expected]
    observed = Counter(diagnostic_key(item) for item in matched)
    assert observed == expected, (sha, sum((expected - observed).values()), sum((observed - expected).values()))
    results.append({"snapshot": sha, "matched": matched})
    print(sha, "matched:", len(matched), flush=True)

runtime = json.loads((FILES / "homeassistant-remaining-runtime.json").read_text(encoding="utf-8"))
output = FILES / "homeassistant-remaining-replay.json"
output.write_text(
    json.dumps(
        {
            "benchmark_records": records,
            "results": results,
            "runtime": runtime,
            "limitation": "No intermediate commit attribution or full integration runtime is claimed.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("saved:", output)
