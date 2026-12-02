import hashlib
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
OWNER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\scikit-learn"
SOURCE = PROJECT / r"sklearn\impute\_knn.py"
VENV = PROJECT.parent / "_scikit-learn_venv"
PROBE = HERE / "sklearn_knn_column_mask_types_independent.py"
SNAPSHOTS = ROOT / r"bis\packages\snap"
NODE = shutil.which("node")
assert NODE


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


records = {item["id"]: item for item in read(HERE / "verification.json") if item["id"] in (527, 528)}
assert set(records) == {527, 528}
source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
runtime = read(HERE / "sklearn-knn-column-mask-independent.json")
assert runtime["source_sha256"] == source_hash
assert runtime["visits_by_line"] == {"320": 66, "327": 40}
assert len(runtime["passed_original_test_bodies"]) == 16


def diagnostic_for(data, record):
    matches = [
        item for item in data["generalDiagnostics"]
        if item["file"].casefold() == str(SOURCE).casefold()
        and item.get("rule") == "reportArgumentType"
        and item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
    ]
    assert len(matches) == 1
    result = matches[0]
    assert result["severity"] == "error"
    assert result["range"]["end"] == {"line": record["line"] - 1, "character": record["col"] + 7}
    return result["message"].removesuffix("\n  ...")


def side(data, expected):
    for record in records.values():
        old = record["old"].removesuffix("\n  ...")
        observed = diagnostic_for(data, record)
        if expected == "old-reordered":
            wanted = old.replace(
                "Any | ndarray[_AnyShape, dtype[Incomplete]]",
                "ndarray[_AnyShape, dtype[Incomplete]] | Any",
            )
        else:
            wanted = record[expected].removesuffix("\n  ...")
        assert observed == wanted


cache_results = {}
for revision, expected in (
    ("a28cce407", "old"), ("bd343ad2a", "old"),
    ("b57fefae2", "old-reordered"), ("ad7828412", "old-reordered"),
    ("ef7d1bf0f", "new"), ("2981f9f1c", "new"),
):
    path = ROOT / "sweep" / revision / "scikit-learn.json"
    data = read(path)
    assert data["summary"]["filesAnalyzed"] == 68
    side(data, expected)
    cache_results[revision] = {"expected": expected, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    if revision in ("ad7828412", "ef7d1bf0f"):
        fresh = read(OWNER / f"sklearn-knn-column-mask-sweep-{revision}.json")
        signature = lambda result: Counter(json.dumps(entry, sort_keys=True) for entry in result["generalDiagnostics"])
        assert signature(fresh) == signature(data)
        side(fresh, expected)
        cache_results[revision]["fresh_sweep_multiset_matches"] = True

unbundled = read(OWNER / "sklearn-knn-primer-unbundled-package-release.json")
assert unbundled["summary"]["filesAnalyzed"] == 675
assert (unbundled["summary"]["errorCount"], unbundled["summary"]["warningCount"]) == (17841, 469)
side(unbundled, "old")
for revision, expected, summary in (
    ("release", "old", "17841 errors, 469 warnings, 0 informations"),
    ("main", "new", "17881 errors, 469 warnings, 0 informations"),
):
    lines = (OWNER / f"sklearn-knn-primer-bundle-{revision}.txt").read_text(
        encoding="utf-8-sig"
    ).splitlines()
    assert lines[-1] == summary
    for record in records.values():
        prefix = f"  {SOURCE}:{record['line']}:{record['col']} - error: "
        indexes = [index for index, line in enumerate(lines) if line.casefold().startswith(prefix.casefold())]
        assert len(indexes) == 1
        index = indexes[0]
        parts = [lines[index][len(prefix):]]
        for line in lines[index + 1:]:
            if not line.startswith(("  \xa0", "    ...")):
                break
            parts.append(line[2:])
        assert "\n".join(parts).removesuffix(" (reportArgumentType)") == record[expected]

environment = dict(os.environ, VIRTUAL_ENV=str(VENV))
environment["PATH"] = str(VENV / "Scripts") + os.pathsep + environment["PATH"]
environment["NODE_OPTIONS"] = "--max-old-space-size=8192"
environment["PYTHONIOENCODING"] = "utf-8"
environment.pop("PYTHONHOME", None)
outputs = {}
for revision in ("a28cce407", "ad7828412", "ef7d1bf0f", "2981f9f1c"):
    snapshot = SNAPSHOTS / revision
    cli = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        NODE, "-e", f"require({json.dumps(str(cli))}).main()", "--",
        "--outputjson", "--typeshedpath", str(snapshot / "typeshed"), str(PROBE),
    ]
    completed = subprocess.run(command, cwd=PROJECT, env=environment, capture_output=True, encoding="utf-8")
    assert completed.returncode == 1 and not completed.stderr, (revision, completed.stderr)
    data = json.loads(completed.stdout)
    diagnostics = data["generalDiagnostics"]
    dense_errors = [d for d in diagnostics if d["severity"] == "error" and d["range"]["start"]["line"] in (8, 9)]
    sparse_errors = [d for d in diagnostics if d["severity"] == "error" and d["range"]["start"]["line"] in (13, 14)]
    reveals = [d["message"] for d in diagnostics if d["severity"] == "information"]
    assert not dense_errors and len(reveals) == 2 and len(sparse_errors) >= 2
    assert all(any(d.get("rule") in ("reportArgumentType", "reportCallIssue") and
                   d["range"]["start"]["line"] == line for d in sparse_errors) for line in (13, 14))
    outputs[revision] = {"command": command, "result": data}
    if revision in ("a28cce407", "ef7d1bf0f", "2981f9f1c"):
        prior = read(OWNER / f"sklearn-knn-column-mask-types-{revision}.json")["result"]
        canonical = lambda result: [
            {key: value for key, value in diagnostic.items() if key != "file"}
            for diagnostic in result["generalDiagnostics"]
        ]
        assert canonical(data) == canonical(prior)

def git(*args):
    return subprocess.check_output(["git", "--no-pager", *args], text=True, encoding="utf-8").strip()


tree_a = git("rev-parse", "ad7828412:packages")
tree_b = git("rev-parse", "bee86dba5:packages")
assert tree_a == tree_b
changed = git("diff", "--name-only", "bee86dba5", "ef7d1bf0f", "--", "packages").splitlines()
production_changes = [path for path in changed if "/src/tests/" not in path]
assert production_changes == ["packages/pyright-internal/src/analyzer/protocols.ts"]
result = {
    "ids": [527, 528], "source_sha256": source_hash,
    "positional_primer_scope": 675, "release_and_main_bundle_messages_match": True,
    "unbundled_release_primer_matches": True, "cached_68_file_sweeps": cache_results,
    "independent_original_test_bodies": len(runtime["passed_original_test_bodies"]),
    "runtime_visits": runtime["visits_by_line"], "static_controls": outputs,
    "predecessor_package_tree": tree_a, "protocol_cache_commit_changed_files": changed,
    "limitations": [
        "Dense operands are accepted and sparse controls rejected in isolation, not a proof of every union consumer.",
        "The original error is retained and Unknown and Any still allow dense arrays.",
        "No causal protocol-cache entry or required interaction with an earlier commit was isolated.",
        "Runtime tests used source-extracted bodies with substituted helpers, not full scikit-learn.",
    ],
}
(HERE / "sklearn-knn-column-mask-independent-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("KNN audit passed: exact messages, 675/68-file scope, fresh sweeps, static controls, and runtime visits")
