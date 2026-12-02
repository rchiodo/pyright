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
SOURCE = PROJECT / r"sklearn\impute\_knn.py"
PROBE = COORD / "sklearn_knn_marker_user_probe.py"
VENV = PROJECT.parent / "_scikit-learn_venv"
records = {item["id"]: item for item in json.loads((HERE / "verification.json").read_bytes())
           if item["id"] in (525, 529, 748, 749, 750, 751)}
assert set(records) == {525, 529, 748, 749, 750, 751}
env = dict(os.environ, VIRTUAL_ENV=str(VENV), PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
           NODE_OPTIONS="--max-old-space-size=8192", PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def signature(diagnostic):
    return json.dumps({key: diagnostic[key] for key in ("file", "severity", "message", "rule", "range")
                       if key in diagnostic}, sort_keys=True, ensure_ascii=False)


def run(command, exit_code, stderr, expected_files):
    process = subprocess.run(command, cwd=PROJECT, env=env, encoding="utf-8", capture_output=True, timeout=600)
    assert process.returncode == exit_code and set(process.stderr.splitlines()) == stderr, (process.returncode, process.stderr)
    data = json.loads(process.stdout)
    assert data["summary"]["filesAnalyzed"] == expected_files
    return data


def count(payload, record, text):
    return sum(
        entry["file"].casefold() == str(SOURCE).casefold()
        and entry["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
        and entry["severity"] == "error" and entry["message"] == text
        for entry in payload["generalDiagnostics"]
    )


source_sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
probe_sha = hashlib.sha256(PROBE.read_bytes()).hexdigest()
coord_probe = load(COORD / "sklearn-knn-marker-user-replay.json")
assert coord_probe["fixture_sha256"] == probe_sha
probes = {}
for revision in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    command = coord_probe[revision]["command"]
    data = run(command, 0, set(), 1)
    assert not data["generalDiagnostics"] and not coord_probe[revision]["diagnostics"]
    probes[revision] = {"command": command, "result": data}
    print(revision, "marker call sites accepted", flush=True)

overlays = {}
for revision in ("bd343ad2a", "b57fefae2"):
    summary = load(COORD / f"sklearn-knn-reveal-summary-{revision}.json")
    data = run(summary["command"], 1, {"Instrumented KNN reveal"}, 68)
    coord_raw = load(Path(summary["raw_output"]))
    assert Counter(map(signature, data["generalDiagnostics"])) == Counter(map(signature, coord_raw["generalDiagnostics"]))
    reveals = [item for item in data["generalDiagnostics"]
               if item["severity"] == "information" and item["file"].casefold() == str(SOURCE).casefold()
               and item["range"]["start"]["line"] + 1 in (284, 305)]
    assert len(reveals) == 4
    cached = load(ROOT / "sweep" / revision / "scikit-learn.json")
    assert Counter(map(signature, cached["generalDiagnostics"])) == Counter(
        map(signature, (item for item in data["generalDiagnostics"] if item not in reveals))
    )
    expected = int(revision == "b57fefae2")
    assert all(count(data, records[ident], records[ident]["new"]) == expected for ident in (525, 529, 748, 749, 751))
    messages = [item["message"] for item in reveals]
    assert sum(" | builtins.bool | " in message for message in messages) == (2 if expected else 0)
    assert 'Type of "valid_mask" is "Unknown"' in messages
    assert 'Type of "non_missing_fix_X" is "Unknown"' in messages
    raw = HERE / f"sklearn-knn-order-independent-reveal-{revision}.json"
    raw.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    overlays[revision] = {"command": summary["command"], "raw_output": str(raw),
                          "ordinary_matches_cached": True, "matches_coordinator": True, "reveals": reveals}
    print(revision, "68-file reveals reproduced", flush=True)

summary = load(COORD / "sklearn-knn-guard-summary-b57fefae2.json")
guard = run(summary["command"], 1, {"Instrumented KNN guard"}, 68)
coord_guard = load(Path(summary["raw_output"]))
assert Counter(map(signature, guard["generalDiagnostics"])) == Counter(map(signature, coord_guard["generalDiagnostics"]))
assert all(count(guard, records[ident], records[ident]["new"]) == 0 for ident in (525, 529, 748, 749, 751))
assert summary["removed_count"] == 6 and summary["added_count"] == 1
guard_path = HERE / "sklearn-knn-order-independent-guard.json"
guard_path.write_text(json.dumps(guard, ensure_ascii=False), encoding="utf-8")

primer = {}
for version in ("release", "main"):
    path = COORD / f"sklearn-knn-primer-bundle-{version}.txt"
    text = path.read_text(encoding="utf-8")
    for ident in (529, 748, 749, 751):
        record = records[ident]
        needle = f'\\sklearn\\impute\\_knn.py:{record["line"]}:{record["col"]} - error: {record["new"].splitlines()[0]}'
        assert text.count(needle) == int(version == "main"), (version, ident)
    retained = records[529]["old"] if version == "release" else records[750]["new"]
    needle = f'\\sklearn\\impute\\_knn.py:340:51 - error: {retained.splitlines()[0]}'
    assert text.count(needle) == 1
    primer[version] = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                       "new_bool_errors": int(version == "main") * 4, "retained_340_argument_error": 1}
assert source_sha == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
result = {
    "ids": [529, 748, 749, 751], "source_sha256": source_sha, "probe_sha256": probe_sha,
    "marker_probes": probes, "overlays": overlays,
    "guard": {"command": summary["command"], "raw_output": str(guard_path),
              "matches_coordinator": True, "removed_count": 6, "added_count": 1},
    "primer_text": primer,
    "limitations": [
        "The assertions are an inference experiment, not a product fix, and also change a logical_not explanation.",
        "ID 529 pairs the new bool warning with an older argument warning that remains separately as ID 750.",
    ],
}
(HERE / "sklearn-knn-order-independent-replay.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("KNN independent static replay passed")
