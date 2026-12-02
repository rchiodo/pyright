import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
OTHER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCES = {
    "sum": ROOT / r"sympy\concrete\summations.py",
    "units": ROOT / r"sympy\physics\units\util.py",
}
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
FULL = Path(r"Q:\src\primer-cmp\full")
SWEEP = Path(r"Q:\src\primer-cmp\sweep")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SHAS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in (2948, 2993)
}
assert set(records) == {2948, 2993}
reference = json.loads((OTHER / "sympy-sum-units-diagnostic-audit.json").read_text(encoding="utf-8"))
overlay_summary = json.loads((OTHER / "sympy-sum-units-overlay-replay.json").read_text(encoding="utf-8"))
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


def target_line(payload, source, line):
    return [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(source).casefold() and d["range"]["start"]["line"] == line - 1
    ]


output = {
    "sources": {name: {"path": str(path), "sha256": hash_file(path)} for name, path in SOURCES.items()},
    "snapshots": {},
    "operand_controls": {},
}
assert all(output["sources"][name]["sha256"] == overlay_summary["source_sha256"][name] for name in SOURCES)
for sha in SHAS:
    full_path = FULL / sha / "sympy.json"
    sweep_path = SWEEP / sha / "sympy.json"
    overlay_path = OTHER / f"sympy-sum-units-overlay-{sha}.json"
    full = json.loads(full_path.read_text(encoding="utf-8"))
    sweep = json.loads(sweep_path.read_text(encoding="utf-8-sig"))
    overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
    assert full["summary"]["filesAnalyzed"] == 1568
    assert sweep["summary"]["filesAnalyzed"] == overlay["summary"]["filesAnalyzed"] == 187
    targets = {}
    for name, identifier, line in (("sum", 2948, 1389), ("units", 2993, 136)):
        full_items = target_line(full, SOURCES[name], line)
        sweep_items = target_line(sweep, SOURCES[name], line)
        assert Counter(map(key, full_items)) == Counter(map(key, sweep_items)), (sha, name)
        expected = records[identifier]["new"]
        matches = [d for d in full_items if d["message"] == expected]
        assert len(matches) == int(sha in SHAS[2:]), (sha, identifier, matches)
        targets[name] = full_items
    ordinary = Counter(key(d) for d in overlay["generalDiagnostics"] if d["severity"] != "information")
    baseline = Counter(key(d) for d in sweep["generalDiagnostics"] if d["severity"] != "information")
    injected = reference["snapshots"][sha]["injected_diagnostic"]
    assert ordinary[key(injected)] == baseline[key(injected)] + 1
    ordinary[key(injected)] -= 1
    ordinary += Counter()
    assert ordinary == baseline, (sha, sum((ordinary - baseline).values()), sum((baseline - ordinary).values()))
    reveals = [
        d["message"] for d in overlay["generalDiagnostics"]
        if d["severity"] == "information"
        and any(d["file"].casefold() == str(path).casefold() for path in SOURCES.values())
        and d["range"]["start"]["line"] in (1387, 134)
    ]
    assert len(reveals) == 4, (sha, reveals)
    output["snapshots"][sha] = {
        "full": str(full_path),
        "full_sha256": hash_file(full_path),
        "sweep": str(sweep_path),
        "sweep_sha256": hash_file(sweep_path),
        "overlay": str(overlay_path),
        "overlay_sha256": hash_file(overlay_path),
        "targets": targets,
        "one_injected_diagnostic_removed": injected,
        "ordinary_multiset_matches": True,
        "reveals": reveals,
    }

probe = HERE / "sympy_sum_units_independent_controls.py"
for sha in SHAS:
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(probe),
    ]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr, (sha, process.returncode, process.stderr)
    payload = json.loads(process.stdout)
    diagnostics = payload["generalDiagnostics"]
    assert [d.get("rule") for d in diagnostics] == ["reportOperatorIssue", None], diagnostics
    assert '"Expr" and "Basic"' in diagnostics[0]["message"]
    assert diagnostics[1]["message"] == 'Type of "factor" is "Mul"'
    output["operand_controls"][sha] = {"command": command, "result": payload}

runtime_source = HERE / "sympy_sum_units_independent_runtime.py"
runtime_command = [
    str(VENV / "Scripts" / "python.exe"), "-B", "-c",
    f"import runpy;runpy.run_path({str(runtime_source)!r},run_name='__main__')",
]
process = subprocess.run(runtime_command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=240)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr, process.stdout)
lines = process.stdout.splitlines()
runtime_lines = [line.removeprefix("RUNTIME_JSON=") for line in lines if line.startswith("RUNTIME_JSON=")]
assert len(runtime_lines) == 1
output["runtime_command"] = runtime_command
output["test_stdout"] = "\n".join(line for line in lines if not line.startswith("RUNTIME_JSON="))
output["runtime"] = json.loads(runtime_lines[0])
output["limits"] = [
    "Cached full and 187-file outputs and coordinator overlays were independently compared, not rerun.",
    "The direct singleton Mul.fromiter precision issue occurs on all versions, so is not a new regression.",
    "The failing Basic input is not established as a documented supported conversion expression.",
]
target = HERE / "sympy-sum-units-independent-audit.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified exact targets, overlay multisets, four static controls, and independent original tests.")
