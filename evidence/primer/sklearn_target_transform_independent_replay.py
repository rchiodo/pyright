import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
COORD = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\scikit-learn"
TARGET = PROJECT / r"sklearn\compose\_target.py"
TRANSFORMER = PROJECT / r"sklearn\preprocessing\_function_transformer.py"
VENV = PROJECT.parent / "_scikit-learn_venv"
SNAPSHOTS = ROOT / r"bis\packages\snap"
PROBE = COORD / "sklearn_target_transform_user_probe.py"
CONFIG = COORD / "sklearn-target-transform-user-config.json"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def signature(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "severity", "message", "rule", "range")
         if name in diagnostic},
        sort_keys=True, ensure_ascii=False,
    )


records = [record for record in load(HERE / "verification.json") if record["id"] in range(714, 723)]
assert {record["id"] for record in records} == set(range(714, 723))
original_files = sorted({
    item["file"].replace("/", "\\") for item in load(HERE / "diags.json") if item["proj"] == "scikit-learn"
})
assert len(original_files) == 68
source_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (TARGET, TRANSFORMER, PROBE)}
env = dict(os.environ, VIRTUAL_ENV=str(VENV), PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
           NODE_OPTIONS="--max-old-space-size=8192", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def run(command, expected_stderr, files_analyzed):
    process = subprocess.run(command, cwd=PROJECT, env=env, encoding="utf-8", capture_output=True, timeout=600)
    assert process.returncode == 1, (process.returncode, process.stderr)
    assert set(process.stderr.splitlines()) == expected_stderr, process.stderr
    data = json.loads(process.stdout)
    assert data["summary"]["filesAnalyzed"] == files_analyzed
    return data


def count(payload, record):
    return sum(
        item["file"].casefold() == str(TARGET).casefold()
        and item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
        and item["severity"] == "error" and item["message"] == record["new"]
        for item in payload["generalDiagnostics"]
    )


probe_result = {}
coord_probe = load(COORD / "sklearn-target-transform-user-replay.json")
expected_lines = {
    line for line, text in enumerate(PROBE.read_text(encoding="utf-8").splitlines(), 1)
    if text.strip().startswith("requires_array_transform(") and text.strip() != "requires_array_transform(identity)"
}
assert len(expected_lines) == 9
for revision in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = SNAPSHOTS / revision
    cli = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [str(NODE), "-e", f"require({json.dumps(str(cli))}).main()", "--",
               "--project", str(CONFIG), "--outputjson", "--typeshedpath", str(snapshot / "typeshed")]
    data = run(command, set(), 1)
    diagnostics = data["generalDiagnostics"]
    assert Counter(map(signature, diagnostics)) == Counter(map(signature, coord_probe[revision]["diagnostics"]))
    assert len(diagnostics) == 9 and all(item["severity"] == "error" for item in diagnostics)
    assert {(item["range"]["start"]["line"] + 1, item.get("rule")) for item in diagnostics} == {
        (line, "reportArgumentType") for line in expected_lines
    }
    probe_result[revision] = {"command": command, "diagnostics": diagnostics, "matches_coordinator": True}
    print(revision, "callback controls reproduced", flush=True)

overlay_result = {}
locations = {
    str(TARGET).casefold(): {264, 276, 279, 280},
    str(TRANSFORMER).casefold(): {241, 244, 298},
}
for revision in ("bd343ad2a", "b57fefae2"):
    summary = load(COORD / f"sklearn-target-transform-overlay-summary-{revision}.json")
    data = run(summary["command"], {"Instrumented target transformer"}, 68)
    coord_raw = load(Path(summary["raw_output"]))
    assert Counter(map(signature, data["generalDiagnostics"])) == Counter(map(signature, coord_raw["generalDiagnostics"]))
    reveals = [
        item for item in data["generalDiagnostics"]
        if item["severity"] == "information" and item["file"].casefold() in locations
        and item["range"]["start"]["line"] + 1 in locations[item["file"].casefold()]
    ]
    assert len(reveals) == 7
    assert {(item["file"].casefold(), item["range"]["start"]["line"] + 1) for item in reveals} == {
        (file, line) for file, lines in locations.items() for line in lines
    }
    cached = load(ROOT / "sweep" / revision / "scikit-learn.json")
    assert Counter(map(signature, cached["generalDiagnostics"])) == Counter(
        map(signature, (item for item in data["generalDiagnostics"] if item not in reveals))
    )
    expected_count = int(revision == "b57fefae2")
    assert all(count(data, record) == expected_count for record in records)
    raw_path = HERE / f"sklearn-target-transform-independent-overlay-{revision}.json"
    raw_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    overlay_result[revision] = {
        "command": summary["command"], "raw_output": str(raw_path), "reveals": reveals,
        "ordinary_matches_cached": True, "matches_coordinator": True,
    }
    print(revision, "original 68-file overlay reproduced", flush=True)

summary = load(COORD / "sklearn-target-transform-cast-summary.json")
cast = run(summary["command"], {"Instrumented transformer input cast"}, 68)
coord_cast = load(Path(summary["raw_output"]))
assert Counter(map(signature, cast["generalDiagnostics"])) == Counter(map(signature, coord_cast["generalDiagnostics"]))
assert all(count(cast, record) == 0 for record in records)
target_errors = [
    item for item in cast["generalDiagnostics"]
    if item["file"].casefold() == str(TARGET).casefold() and item["severity"] == "error"
    and item["range"]["start"]["line"] + 1 in (282, 283)
]
assert not target_errors
cast_path = HERE / "sklearn-target-transform-independent-cast.json"
cast_path.write_text(json.dumps(cast, ensure_ascii=False), encoding="utf-8")
assert source_hashes == {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (TARGET, TRANSFORMER, PROBE)}
result = {
    "ids": sorted(record["id"] for record in records), "source_sha256": source_hashes,
    "config": load(CONFIG), "probe": probe_result, "overlays": overlay_result,
    "cast": {"command": summary["command"], "raw_output": str(cast_path),
             "matches_coordinator": True, "remaining_line_282_283_errors": 0},
    "limitations": [
        "The cast is an inference experiment, not a valid general fix; the transformer can accept sparse data.",
        "The callback calls are untyped, and invalid callback returns violate the documented two-dimensional array contract.",
    ],
}
(HERE / "sklearn-target-transform-independent-replay.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Target transformer independent static replay passed", flush=True)
