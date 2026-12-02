import copy
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
OTHER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\sympy"
VENV = PROJECT.parent / "_sympy_venv"
SNAPSHOTS = ROOT / r"bis\packages\snap"
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
CASES = {
    1562: ("limits", r"sympy\concrete\expr_with_limits.py", 556),
    1654: ("relational", r"sympy\core\relational.py", 785),
    2908: ("matchpy", r"sympy\utilities\matchpy_connector.py", 292),
    3029: ("fourier", r"sympy\series\fourier.py", 604),
}
records = {
    r["id"]: r for r in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if r["id"] in CASES
}
assert set(records) == set(CASES)
coordinator = {
    "limits": json.loads((OTHER / "sympy-limits-relational-diagnostic-audit.json").read_text(encoding="utf-8")),
    "matchpy": json.loads((OTHER / "sympy-matchpy-fourier-diagnostic-audit.json").read_text(encoding="utf-8")),
}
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


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(d, fourier_overlay=False):
    item = copy.deepcopy(d)
    if fourier_overlay and item["file"].casefold() == str(PROJECT / CASES[3029][1]).casefold():
        prefix = "reveal_type(self.function); reveal_type(other); "
        for endpoint in ("start", "end"):
            p = item["range"][endpoint]
            if p["line"] == 603 and p["character"] >= 12 + len(prefix):
                p["character"] -= len(prefix)
    return json.dumps(
        {name: item[name] for name in ("file", "severity", "message", "rule", "range") if name in item},
        sort_keys=True,
        ensure_ascii=False,
    )


output = {"snapshots": {}, "overlays": {}, "controls": {}, "minimal": {}}
for identifier, (_, suffix, line) in CASES.items():
    group = "limits" if identifier in (1562, 1654) else "matchpy"
    shas = ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c") if group == "limits" else (
        "a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"
    )
    output["snapshots"][str(identifier)] = {}
    for sha in shas:
        old = sha in shas[:2]
        full_path = HERE / "sympy-order-full-e4967c79c.json" if sha == "e4967c79c" else (
            ROOT / "full" / sha / "sympy.json"
        )
        sweep_path = OTHER / "sympy-limits-relational-original-e4967c79c.json" if sha == "e4967c79c" else (
            ROOT / "sweep" / sha / "sympy.json"
        )
        full, sweep = load(full_path), load(sweep_path)
        assert full["summary"]["filesAnalyzed"] == 1568
        assert sweep["summary"]["filesAnalyzed"] == 187
        results = []
        for data in (full, sweep):
            targets = [
                d for d in data["generalDiagnostics"]
                if d["file"].casefold() == str(PROJECT / suffix).casefold()
                and d["range"]["start"]["line"] == line - 1
            ]
            expected = records[identifier]["old" if old else "new"]
            matching = [d for d in targets if d["message"] == expected]
            assert len(matching) == int(expected is not None), (identifier, sha, targets)
            results.append(targets)
        assert Counter(map(key, results[0])) == Counter(map(key, results[1]))
        assert results[0] == coordinator[group]["snapshots"][sha]["target_messages"][str(identifier)]
        output["snapshots"][str(identifier)][sha] = {
            "full": str(full_path), "sweep": str(sweep_path),
            "full_sha256": digest(full_path), "sweep_sha256": digest(sweep_path),
            "targets": results[0],
        }

for group, shas in (
    ("limits-relational", ("e4967c79c", "a07bbdeae")),
    ("matchpy-fourier", ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")),
):
    summary = load(OTHER / f"sympy-{group}-overlay-replay.json")
    output["overlays"][group] = {}
    for sha in shas:
        entry = summary["builds"][sha]
        original = load(Path(entry["cached"]))
        overlay = load(Path(entry["output"]))
        assert overlay["summary"]["filesAnalyzed"] == original["summary"]["filesAnalyzed"] == 187
        old = Counter(key(d) for d in original["generalDiagnostics"] if d["severity"] != "information")
        observed = Counter(
            key(d, fourier_overlay=group == "matchpy-fourier")
            for d in overlay["generalDiagnostics"] if d["severity"] != "information"
        )
        assert observed == old and entry["ordinary_diagnostics_match_cached"], (group, sha)
        output["overlays"][group][sha] = {
            "path": entry["output"], "sha256": digest(Path(entry["output"])),
            "ordinary_diagnostic_multiset_matches": True, "reveals": entry["reveals"],
        }

for group, shas in (
    ("limits-relational", ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c")),
    ("matchpy-fourier", ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")),
):
    reference = load(OTHER / f"sympy-{group}-controls-replay.json")
    source = OTHER / f"sympy_{group.replace('-', '_')}_controls.py"
    assert digest(source) == reference["source_sha256"]
    output["controls"][group] = {}
    for sha in shas:
        snapshot = SNAPSHOTS / sha
        entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
        command = [
            str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
            "--project", str(PROJECT), "--typeshedpath", str(snapshot / "typeshed"),
            "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(source),
        ]
        process = subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, encoding="utf-8", timeout=120)
        assert process.returncode == 1 and not process.stderr, (group, sha, process.stderr)
        result = json.loads(process.stdout)
        assert result["generalDiagnostics"] == reference["results"][sha]["output"]["generalDiagnostics"]
        output["controls"][group][sha] = {"command": command, "result": result}

for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
        "--project", str(PROJECT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"),
        str(HERE / "sympy_fourier_add_minimal.py"), str(PROJECT / CASES[3029][1]),
    ]
    process = subprocess.run(command, cwd=PROJECT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.stderr)
    result = json.loads(process.stdout)
    target_diagnostics = [
        d for d in result["generalDiagnostics"]
        if d["file"].casefold() == str(PROJECT / CASES[3029][1]).casefold()
        and d["range"]["start"]["line"] == CASES[3029][2] - 1
        and d["message"] == records[3029]["new"]
    ]
    assert len(target_diagnostics) == int(sha in ("b57fefae2", "2981f9f1c"))
    assert not any(
        d["file"].casefold() == str(HERE / "sympy_fourier_add_minimal.py").casefold()
        and d["severity"] != "information"
        for d in result["generalDiagnostics"]
    )
    output["minimal"][sha] = {"command": command, "result": result}

runtime = load(HERE / "sympy-four-cases-independent-runtime.json")
for group in ("sympy-limits-relational-runtime.json", "sympy-matchpy-fourier-runtime.json"):
    reference = load(OTHER / group)
    for path, sha256 in reference["sources"].items():
        assert digest(Path(path)) == sha256
        assert runtime["sources"][path] == sha256
assert runtime["pytest_exit_code"] == 0
assert runtime["minimal_fourier_result_type"].endswith(".FourierSeries")
assert runtime["fourier_non_expr_failure"] and runtime["summand_non_expr_failure"]
output["independent_runtime"] = runtime
output["limitations"] = [
    "Cached full and sweep snapshots and coordinator overlays were compared, not rerun.",
    "Five original tests and four-build controls were independently rerun; not the full project suite.",
    "The MatchPy runtime used a separately installed session-local dependency absent from the primer venv.",
    "Invalid Basic inputs violate documented expression contracts, and existing warnings remain at 1562/1654.",
]
(HERE / "sympy-four-cases-independent-audit.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Verified exact targets, ordinary overlay multisets, controls and independent runtime.")
