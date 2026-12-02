import copy
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
FULL = Path(r"Q:\src\primer-cmp\full")
SWEEP = Path(r"Q:\src\primer-cmp\sweep")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SHAS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
CASES = {
    "root": {
        "id": 1897,
        "source": ROOT / r"sympy\polys\rootconditions.py",
        "line": 50,
        "indent": 8,
        "prefix": "reveal_type(pz); reveal_type(K); reveal_type(pq); ",
    },
    "poly": {
        "id": 2323,
        "source": ROOT / r"sympy\polys\tests\test_polyroots.py",
        "line": 229,
        "indent": 4,
        "prefix": "reveal_type(sol); reveal_type(sol[0]); ",
    },
}
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8-sig"))
    if item["id"] in (1897, 2323)
}
assert set(records) == {1897, 2323}
files = sorted({
    item["file"].replace("/", "\\")
    for item in json.loads((HERE / "diags.json").read_text(encoding="utf-8"))
    if item["proj"] == "sympy"
})
assert len(files) == 187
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


def targets(payload, case):
    return [
        d for d in payload["generalDiagnostics"]
        if d["file"].casefold() == str(case["source"]).casefold()
        and d["range"]["start"]["line"] == case["line"] - 1
    ]


def normalized_ordinary(payload):
    ordinary = []
    probes = []
    for d in payload["generalDiagnostics"]:
        if d["severity"] == "information":
            continue
        item = copy.deepcopy(d)
        for case in CASES.values():
            if (
                item["file"].casefold() == str(case["source"]).casefold()
                and item["range"]["start"]["line"] == case["line"] - 1
            ):
                if item["range"]["start"]["character"] < case["indent"] + len(case["prefix"]):
                    probes.append(item)
                    break
                for endpoint in ("start", "end"):
                    if item["range"][endpoint]["line"] == case["line"] - 1:
                        item["range"][endpoint]["character"] -= len(case["prefix"])
        else:
            ordinary.append(item)
    return Counter(map(key, ordinary)), probes


output = {
    "sources": {name: {"path": str(case["source"]), "sha256": hash_file(case["source"])}
                for name, case in CASES.items()},
    "snapshots": {},
    "overlays": {},
    "controls": {},
}
for sha in SHAS:
    full_path = FULL / sha / "sympy.json"
    sweep_path = SWEEP / sha / "sympy.json"
    full = json.loads(full_path.read_text(encoding="utf-8"))
    sweep = json.loads(sweep_path.read_text(encoding="utf-8-sig"))
    assert full["summary"]["filesAnalyzed"] == 1568
    assert sweep["summary"]["filesAnalyzed"] == len(files)
    result = {}
    for name, case in CASES.items():
        full_items = targets(full, case)
        sweep_items = targets(sweep, case)
        expected = records[case["id"]]["old" if sha in SHAS[:2] else "new"]
        exact = [d for d in full_items if d["message"] == expected]
        assert len(exact) == int(expected is not None), (sha, name, full_items)
        result[name] = {
            "full_targets": full_items,
            "sweep_targets": sweep_items,
            "full_and_sweep_multiset_match": Counter(map(key, full_items)) == Counter(map(key, sweep_items)),
        }
    output["snapshots"][sha] = {"full": str(full_path), "sweep": str(sweep_path), "targets": result}

for sha in SHAS[1:3]:
    snapshot = SNAPSHOTS / sha
    overlay = HERE / "sympy_root_poly_overlay.js"
    expression = (
        f"require({json.dumps(str(overlay))})({json.dumps(str(snapshot))}, "
        f"{json.dumps(str(CASES['root']['source']))}, {json.dumps(str(CASES['poly']['source']))})"
    )
    command = [str(NODE), "-e", expression, "--", "--outputjson",
               "--typeshedpath", str(snapshot / "typeshed"), *files]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=240)
    assert process.returncode in (0, 1), (sha, process.returncode, process.stderr)
    assert all(str(case["source"]).casefold() in process.stderr.casefold() for case in CASES.values())
    payload = json.loads(process.stdout)
    assert payload["summary"]["filesAnalyzed"] == len(files)
    raw = HERE / f"sympy-root-poly-overlay-{sha}.json"
    raw.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    cached = json.loads((SWEEP / sha / "sympy.json").read_text(encoding="utf-8-sig"))
    baseline = Counter(key(d) for d in cached["generalDiagnostics"] if d["severity"] != "information")
    ordinary, probes = normalized_ordinary(payload)
    reveals = {
        name: [d for d in targets(payload, case) if d["severity"] == "information"]
        for name, case in CASES.items()
    }
    output["overlays"][sha] = {
        "command": command,
        "stderr": process.stderr,
        "raw": str(raw),
        "ordinary_diagnostic_multiset_matches": ordinary == baseline,
        "baseline_only": [json.loads(d) for d in (baseline - ordinary).elements()],
        "overlay_only": [json.loads(d) for d in (ordinary - baseline).elements()],
        "probe_errors": probes,
        "reveals": reveals,
    }
    print(sha, "ordinary multiset match", ordinary == baseline, "probe errors", len(probes), flush=True)

probe = HERE / "sympy_root_poly_controls.py"
for sha in SHAS:
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--", "--outputjson",
               "--project", str(ROOT), "--typeshedpath", str(snapshot / "typeshed"),
               "--pythonpath", str(VENV / "Scripts" / "python.exe"), str(probe)]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=120)
    assert process.returncode in (0, 1) and not process.stderr, (sha, process.returncode, process.stderr)
    output["controls"][sha] = {"command": command, "result": json.loads(process.stdout)}

runtime_source = HERE / "sympy_root_poly_runtime.py"
runtime_command = [
    str(VENV / "Scripts" / "python.exe"), "-B", "-c",
    f"import runpy;runpy.run_path({str(runtime_source)!r},run_name='__main__')",
]
output["runtime_command"] = runtime_command
runtime_path = HERE / "sympy-root-poly-runtime.json"
output["runtime"] = json.loads(runtime_path.read_text(encoding="utf-8"))
output["runtime_source_sha256"] = hash_file(runtime_source)
output["controls_source_sha256"] = hash_file(probe)
assert output["runtime"]["pytest_exit_code"] == 0
target = HERE / "sympy-root-poly-audit.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", target, flush=True)
