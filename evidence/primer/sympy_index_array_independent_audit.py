import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
OTHER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
FULL = Path(r"Q:\src\primer-cmp\full")
SWEEP = Path(r"Q:\src\primer-cmp\sweep")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SHAS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
IDS = (1714, 2805, 2856, 3026)
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in IDS
}
assert set(records) == set(IDS)
indexed_audit = json.loads((OTHER / "sympy-indexed-kane-diagnostic-audit.json").read_text(encoding="utf-8"))
array_audit = json.loads((OTHER / "sympy-array-mathml-diagnostic-audit.json").read_text(encoding="utf-8"))
indexed_runtime = json.loads((OTHER / "sympy-indexed-kane-runtime.json").read_text(encoding="utf-8"))
array_runtime = json.loads((OTHER / "sympy-array-mathml-runtime.json").read_text(encoding="utf-8"))
env = dict(os.environ)
env.update(
    VIRTUAL_ENV=str(VENV),
    PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
    NODE_OPTIONS="--max-old-space-size=8192",
    PYTHONIOENCODING="utf-8",
    PYTHONDONTWRITEBYTECODE="1",
)
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(d):
    return json.dumps(
        {name: d[name] for name in ("file", "severity", "message", "rule", "range") if name in d},
        sort_keys=True,
        ensure_ascii=False,
    )


def target(payload, record):
    source = ROOT / record["file"].replace("/", "\\")
    return [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(source).casefold()
        and d["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
    ]


output = {"snapshots": {}, "coordinator_overlays": {}, "controls": {}, "minimal_mathml": {}}
for observed in (indexed_runtime, array_runtime):
    assert observed["pytest_result"] == 0
    for path, digest in observed["sources"].items():
        assert hash_file(Path(path)) == digest, path
for sha in SHAS:
    full_path = FULL / sha / "sympy.json"
    sweep_path = SWEEP / sha / "sympy.json"
    full = json.loads(full_path.read_text(encoding="utf-8"))
    sweep = json.loads(sweep_path.read_text(encoding="utf-8-sig"))
    assert full["summary"]["filesAnalyzed"] == 1568
    assert sweep["summary"]["filesAnalyzed"] == 187
    results = {}
    for identifier in IDS:
        full_items = target(full, records[identifier])
        sweep_items = target(sweep, records[identifier])
        assert Counter(map(key, full_items)) == Counter(map(key, sweep_items)), (sha, identifier)
        expected = records[identifier]["old" if sha in SHAS[:2] else "new"]
        assert sum(d["message"] == expected for d in full_items) == int(expected is not None)
        results[str(identifier)] = full_items
    output["snapshots"][sha] = {"full": str(full_path), "sweep": str(sweep_path), "targets": results}

for name in ("kane", "array"):
    output["coordinator_overlays"][name] = {}
    for sha in SHAS[1:3]:
        overlay_path = OTHER / f"sympy-{name}-overlay-{sha}.json"
        overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
        sweep = json.loads((SWEEP / sha / "sympy.json").read_text(encoding="utf-8-sig"))
        baseline = Counter(key(d) for d in sweep["generalDiagnostics"] if d["severity"] != "information")
        observed = Counter(key(d) for d in overlay["generalDiagnostics"] if d["severity"] != "information")
        assert baseline == observed, (name, sha, len(baseline - observed), len(observed - baseline))
        summary = json.loads((OTHER / f"sympy-{name}-overlay-replay.json").read_text(encoding="utf-8"))
        reveals = summary["builds"][sha]["reveals"]
        output["coordinator_overlays"][name][sha] = {
            "path": str(overlay_path),
            "sha256": hash_file(overlay_path),
            "ordinary_diagnostic_multiset_matches": True,
            "reveals": reveals,
        }

probe = HERE / "sympy_index_array_independent_controls.py"
for sha in SHAS:
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
               "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
               "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(probe)]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr, (sha, process.returncode, process.stderr)
    payload = json.loads(process.stdout)
    rules = [d.get("rule") for d in payload["generalDiagnostics"]]
    assert rules == [
        "reportOperatorIssue", "reportOperatorIssue", "reportOperatorIssue",
        "reportArgumentType", "reportAssignmentType", "reportOperatorIssue",
    ], (sha, rules)
    output["controls"][sha] = {"command": command, "result": payload}
    minimal = HERE / "sympy_mathml_minimal.py"
    minimal_command = command[:-1] + [str(minimal)]
    process = subprocess.run(minimal_command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr, (sha, process.returncode, process.stderr)
    minimal_result = json.loads(process.stdout)
    diagnostics = minimal_result["generalDiagnostics"]
    assert sum(d.get("rule") == "reportIndexIssue" for d in diagnostics) == 2
    operators = [d for d in diagnostics if d.get("rule") == "reportOperatorIssue"]
    assert len(operators) == int(sha in SHAS[2:])
    assert all(d["message"] == records[3026]["new"] for d in operators)
    output["minimal_mathml"][sha] = {"command": minimal_command, "result": minimal_result}

indexed_events = indexed_runtime["observations"]
array_events = array_audit["array_line_events"]
mathml_events = array_audit["mathml_line_events"]
assert len([e for e in indexed_events if e["kind"] == "indexed"]) == 3
assert len([e for e in indexed_events if e["kind"] == "kane"]) == 2
assert len(array_events) == 3 and all(not e["nested_python_tuple_annotation_matches"] for e in array_events)
assert mathml_events and all(e["product_type"] == "sympy.core.mul.Mul" for e in mathml_events)
output["coordinator_indexed_runtime"] = str(OTHER / "sympy-indexed-kane-runtime.json")
output["coordinator_array_runtime"] = str(OTHER / "sympy-array-mathml-runtime.json")
output["coordinator_indexed_audit"] = str(OTHER / "sympy-indexed-kane-diagnostic-audit.json")
output["coordinator_array_audit"] = str(OTHER / "sympy-array-mathml-diagnostic-audit.json")
output["independent_runtime"] = json.loads((HERE / "sympy-index-array-independent-runtime.json").read_text(encoding="utf-8"))
assert output["independent_runtime"]["pytest_exit_code"] == 0
output["limits"] = [
    "Original full and sweep snapshots and coordinator overlays were compared, not rerun.",
    "Only the MathML original test was independently rerun; other original test observations are coordinator evidence.",
    "The retained warnings at 1714, 2805 and 2856 are judged only for their changed details.",
]
target_path = HERE / "sympy-index-array-independent-audit.json"
target_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified exact targets, overlay multisets, four-build controls, and independent MathML test.")
