import json
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")


def record_key(record):
    return (
        record["file"].casefold(),
        record["start"]["line"],
        record["start"]["character"],
        record["end"]["line"],
        record["end"]["character"],
        record["old_rule"],
        record["old_message"],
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
    if item["kind"] == "removed"
    and (
        (item["file"].endswith(r"\aprilaire\climate.py") and item["start"]["line"] == 108)
        or (
            item["file"].endswith(r"\zwave_js\cover.py")
            and item["start"]["line"] in {102, 115, 208, 221}
        )
        or (item["file"].endswith(r"\image_processing\__init__.py") and item["start"]["line"] == 226)
    )
]
expected = {record_key(record) for record in records}
assert len(expected) == 6
paths = sorted({record["file"] for record in records})
assert len(paths) == 3
target_spans = {key[:5] for key in expected}
results = []
for sha in ("a28cce407", "2981f9f1c"):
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
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [item for item in diagnostics if diagnostic_key(item) in expected]
    same_span = [item for item in diagnostics if diagnostic_key(item)[:5] in target_spans]
    assert {diagnostic_key(item) for item in matched} == (expected if sha == "a28cce407" else set())
    if sha == "2981f9f1c":
        assert not same_span
    results.append({"snapshot": sha, "matched": matched, "same_span": same_span})
    print(sha, "matched:", len(matched))

runtime = json.loads((FILES / "homeassistant-enum-and-typeddict-runtime.json").read_text(encoding="utf-8"))
assert len(runtime["climate_results"]) == 4
assert len(runtime["cover_results"]) == 4
assert len(runtime["face_results"]) == 5
output = FILES / "homeassistant-expected-removals-replay.json"
output.write_text(
    json.dumps(
        {
            "benchmark_records": records,
            "results": results,
            "limitation": "No intermediate commit attribution or full integration runtime is claimed.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("saved:", output)
