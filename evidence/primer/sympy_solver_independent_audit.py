import copy
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
OTHER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\solvers\solvers.py"
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
FULL = Path(r"Q:\src\primer-cmp\full")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SHAS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in (2735, 2736)
}
assert set(records) == {2735, 2736}
reference = json.loads((OTHER / "sympy-solver-diagnostic-audit.json").read_text(encoding="utf-8"))
prefix = "reveal_type(f); reveal_type(rhs); "


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "severity", "message", "rule", "range") if name in diagnostic},
        sort_keys=True,
        ensure_ascii=False,
    )


def normalize(diagnostic):
    item = copy.deepcopy(diagnostic)
    if item["file"].casefold() == str(SOURCE).casefold() and item["range"]["start"]["line"] == 2741:
        for endpoint in ("start", "end"):
            item["range"][endpoint]["character"] -= len(prefix)
    return item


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
output = {
    "source": str(SOURCE),
    "source_sha256": sha256(SOURCE),
    "snapshots": {},
    "full_overlay_comparison": {},
    "operand_controls": {},
}
assert output["source_sha256"] == reference["source_sha256"]
for revision in SHAS:
    path = FULL / revision / "sympy.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["summary"]["filesAnalyzed"] == 1568
    assert sha256(path) == reference["full_project_snapshots"][revision]["sha256"]
    old = revision in ("a28cce407", "bd343ad2a")
    targets = {}
    for identifier, record in records.items():
        found = [
            d for d in payload["generalDiagnostics"]
            if d["file"].casefold() == str(SOURCE).casefold()
            and d["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
        ]
        expected = record["old"] if old else record["new"]
        assert len(found) == (1 if expected else 0), (revision, identifier, found)
        assert all(d["message"] == expected and d["rule"] == "reportOperatorIssue" for d in found)
        targets[str(identifier)] = found
    output["snapshots"][revision] = {"path": str(path), "sha256": sha256(path), "targets": targets}

for revision in ("bd343ad2a", "b57fefae2"):
    base = json.loads((FULL / revision / "sympy.json").read_text(encoding="utf-8"))
    overlay_path = OTHER / f"sympy-solver-full-overlay-{revision}.json"
    overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
    original = Counter(key(d) for d in base["generalDiagnostics"] if d["severity"] != "information")
    instrumented = Counter(
        key(normalize(d)) for d in overlay["generalDiagnostics"] if d["severity"] != "information"
    )
    assert original == instrumented, (revision, len(original - instrumented), len(instrumented - original))
    reveals = [
        d["message"] for d in overlay["generalDiagnostics"]
        if d["file"].casefold() == str(SOURCE).casefold()
        and d["severity"] == "information"
        and d["range"]["start"]["line"] in (2178, 2741)
    ]
    rhs = "Basic" if revision == "bd343ad2a" else "Basic | Integer"
    f = "Unknown | Expr | AssocOp* | Mul" if revision == "bd343ad2a" else "Unknown | Expr | Mul"
    assert reveals == [
        'Type of "lhs" is "Basic | Unknown"',
        f'Type of "rhs" is "{rhs}"',
        f'Type of "f" is "{f}"',
        'Type of "rhs" is "Expr | Unknown"',
    ], reveals
    output["full_overlay_comparison"][revision] = {
        "overlay": str(overlay_path),
        "sha256": sha256(overlay_path),
        "ordinary_diagnostic_multiset_matches": True,
        "reveals": reveals,
    }

probe = HERE / "sympy_solver_operand_control.py"
marker = next(i for i, line in enumerate(probe.read_text(encoding="utf-8").splitlines()) if "return lhs - rhs" in line)
for revision in SHAS:
    snapshot = SNAPSHOTS / revision
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--",
        "--outputjson", "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
        "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(probe),
    ]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode == 1 and not process.stderr, (revision, process.returncode, process.stderr)
    payload = json.loads(process.stdout)
    diagnostics = payload["generalDiagnostics"]
    assert len(diagnostics) == 1
    assert diagnostics[0]["rule"] == "reportOperatorIssue"
    assert diagnostics[0]["range"]["start"]["line"] == marker
    assert '"AssocOp" and "Expr"' in diagnostics[0]["message"]
    output["operand_controls"][revision] = {"command": command, "diagnostics": diagnostics}

runtime_source = HERE / "sympy_solver_independent_runtime.py"
runtime_command = [
    str(VENV / "Scripts" / "python.exe"),
    "-B",
    "-c",
    f"import runpy; runpy.run_path({str(runtime_source)!r}, run_name='__main__')",
]
process = subprocess.run(runtime_command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr)
output["runtime_command"] = runtime_command
output["runtime"] = json.loads(process.stdout)
output["limits"] = [
    "Cached full-project snapshots and the coordinator's fresh full overlays were independently compared, not rerun.",
    "The direct non-Expr AssocOp control is not shown to reach the original _tsolve site.",
    "One successful original-site expression does not establish the full logcombine return contract.",
]
target = HERE / "sympy-solver-2735-2736-independent-audit.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Verified exact full-project targets, full overlay multisets, four static controls, and runtime witnesses.")
