import copy
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
FULL = Path(r"Q:\src\primer-cmp\full")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SHAS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
REUSE_SAVED = sys.argv[1:] == ["--reuse-saved"]
CASES = {
    "decorator": {
        "id": 2909,
        "source": ROOT / r"sympy\utilities\tests\test_decorator.py",
        "line": 57,
        "prefix": "reveal_type(new_my_func); reveal_type(new_my_func(x)); ",
    },
    "series": {
        "id": 2508,
        "source": ROOT / r"sympy\series\tests\test_series.py",
        "line": 160,
        "prefix": "reveal_type(TestF(0)); reveal_type(x*Subs(Derivative(TestF(x), x), x, 0)); ",
    },
}
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in (2508, 2909)
}
assert set(records) == {2508, 2909}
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


def targets(payload, case):
    record = records[case["id"]]
    return [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(case["source"]).casefold()
        and d["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
    ]


def key(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "severity", "message", "rule", "range") if name in diagnostic},
        sort_keys=True,
        ensure_ascii=False,
    )


def normalized_ordinary(payload, case):
    ordinary = []
    probe_errors = []
    for diagnostic in payload["generalDiagnostics"]:
        if diagnostic["severity"] == "information":
            continue
        item = copy.deepcopy(diagnostic)
        if (
            item["file"].casefold() == str(case["source"]).casefold()
            and item["range"]["start"]["line"] == case["line"] - 1
        ):
            if item["range"]["start"]["character"] < 4 + len(case["prefix"]):
                probe_errors.append(item)
                continue
            for endpoint in ("start", "end"):
                if item["range"][endpoint]["line"] == case["line"] - 1:
                    item["range"][endpoint]["character"] -= len(case["prefix"])
        ordinary.append(item)
    return Counter(map(key, ordinary)), probe_errors


output = {
    "sources": {name: {"path": str(case["source"]), "sha256": hash_file(case["source"])} for name, case in CASES.items()},
    "full_snapshots": {},
    "selected_files": {},
    "overlays": {},
}
for sha in SHAS:
    snapshot = FULL / sha / "sympy.json"
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    assert payload["summary"]["filesAnalyzed"] == 1568
    output["full_snapshots"][sha] = {"path": str(snapshot), "sha256": hash_file(snapshot), "targets": {}}
    for name, case in CASES.items():
        found = targets(payload, case)
        expected = records[case["id"]]["old" if sha in SHAS[:2] else "new"]
        exact = [d for d in found if d["message"] == expected]
        assert len(exact) == 1, (name, sha, found)
        output["full_snapshots"][sha]["targets"][name] = exact

for name, case in CASES.items():
    output["selected_files"][name] = {}
    output["overlays"][name] = {}
    for sha in SHAS:
        snapshot = SNAPSHOTS / sha
        entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
        common = [
            "--", "--outputjson", "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
            "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(case["source"]),
        ]
        command = [str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", *common]
        original_path = HERE / f"sympy-small-unsampled-{name}-{sha}.json"
        if REUSE_SAVED:
            payload = json.loads(original_path.read_text(encoding="utf-8"))
            exit_code = None
        else:
            process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=180)
            assert process.returncode in (0, 1) and not process.stderr, (name, sha, process.stderr)
            exit_code = process.returncode
            payload = json.loads(process.stdout)
            original_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        assert payload["summary"]["filesAnalyzed"] == 1
        expected = records[case["id"]]["old" if sha in SHAS[:2] else "new"]
        selected_targets = targets(payload, case)
        output["selected_files"][name][sha] = {
            "command": command,
            "exit_code": exit_code,
            "reused_saved_output": REUSE_SAVED,
            "summary": payload["summary"],
            "target_matches_full_message": any(d["message"] == expected for d in selected_targets),
            "targets": selected_targets,
            "raw": str(original_path),
            "raw_sha256": hash_file(original_path),
        }
        if sha not in ("bd343ad2a", "b57fefae2"):
            continue
        overlay = HERE / "sympy_small_unsampled_overlay.js"
        expression = (
            f"require({json.dumps(str(overlay))})"
            f"({json.dumps(str(snapshot))}, {json.dumps(str(case['source']))}, {json.dumps(name)})"
        )
        command = [str(NODE), "-e", expression, *common]
        overlay_path = HERE / f"sympy-small-unsampled-{name}-overlay-{sha}.json"
        if REUSE_SAVED:
            instrumented = json.loads(overlay_path.read_text(encoding="utf-8"))
            stderr = None
        else:
            process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=180)
            assert process.returncode in (0, 1) and f"Instrumented {name}" in process.stderr
            stderr = process.stderr
            instrumented = json.loads(process.stdout)
            overlay_path.write_text(json.dumps(instrumented, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        old = Counter(key(d) for d in payload["generalDiagnostics"] if d["severity"] != "information")
        new, probe_errors = normalized_ordinary(instrumented, case)
        reveals = [
            d for d in instrumented["generalDiagnostics"]
            if d["file"].casefold() == str(case["source"]).casefold()
            and d["severity"] == "information"
            and d["range"]["start"]["line"] == case["line"] - 1
        ]
        output["overlays"][name][sha] = {
            "command": command,
            "stderr": stderr,
            "reused_saved_output": REUSE_SAVED,
            "ordinary_diagnostic_multiset_matches": old == new,
            "baseline_only": [json.loads(d) for d in (old - new).elements()],
            "overlay_only": [json.loads(d) for d in (new - old).elements()],
            "probe_errors": probe_errors,
            "reveals": reveals,
            "raw": str(overlay_path),
            "raw_sha256": hash_file(overlay_path),
        }
        print(name, sha, "target matches", output["selected_files"][name][sha]["target_matches_full_message"],
              "ordinary matches", old == new, "reveals", [d["message"] for d in reveals], flush=True)

runtime_source = HERE / "sympy_small_unsampled_runtime.py"
runtime_command = [
    str(VENV / "Scripts" / "python.exe"), "-B", "-c",
    f"import runpy; runpy.run_path({str(runtime_source)!r}, run_name='__main__')",
]
process = subprocess.run(runtime_command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=180)
assert process.returncode == 0 and not process.stderr, (process.returncode, process.stderr, process.stdout)
lines = process.stdout.splitlines()
runtime_lines = [line.removeprefix("RUNTIME_JSON=") for line in lines if line.startswith("RUNTIME_JSON=")]
assert len(runtime_lines) == 1
output["runtime_command"] = runtime_command
output["runtime_test_stdout"] = "\n".join(line for line in lines if not line.startswith("RUNTIME_JSON="))
output["runtime"] = json.loads(runtime_lines[0])
output["limits"] = [
    "Original endpoint snapshots cover the full project; fresh selected-file and overlay runs are scoped to one file.",
    "The runtime executes two selected original tests, not the full project suite.",
]
target = HERE / "sympy-small-unsampled-audit.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", target, flush=True)
