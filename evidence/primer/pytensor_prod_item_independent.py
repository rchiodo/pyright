import json
import os
import subprocess
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
audit = json.loads((coordinator / "pytensor-shape-prod-item-audit.json").read_text(encoding="utf-8"))
static = json.loads((coordinator / "pytensor-shape-prod-item-static.json").read_text(encoding="utf-8"))
runtime = json.loads((coordinator / "pytensor-shape-prod-item-runtime.json").read_text(encoding="utf-8"))
versions = ("a28cce407", "bd343ad2a", "b57fefae2", "bcdd89225", "3c6d80ab9", "2981f9f1c")
target_ids = {3441, 3442, 3457, 3458}
records = {
    r["id"]: r
    for r in json.loads((here / "attributed.json").read_text(encoding="utf-8"))
    if r["id"] in target_ids
}
assert set(records) == target_ids == {r["id"] for r in audit["records"]}
venv = Path(static["venv"])
env = dict(os.environ)
env["VIRTUAL_ENV"] = str(venv)
env["PATH"] = str(venv / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"


def signature(diagnostic):
    start = diagnostic["range"]["start"]
    end = diagnostic["range"]["end"]
    return (
        start["line"] + 1,
        start["character"] + 1,
        end["line"] + 1,
        end["character"] + 1,
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {
    "ids": sorted(target_ids),
    "versions": {},
    "original_selected_files_reused_from_coordinator": True,
    "independent_probe_replayed": True,
}
for sha in versions:
    for name in ("basic", "shape"):
        evidence = static["files"][name]["builds"][sha]
        assert evidence["overlay_preserves_all_ordinary_diagnostics"]
        assert not evidence["ordinary_missing"] and not evidence["ordinary_extra"]
        assert not evidence["overlay_extra_diagnostics"] and not evidence["selected_only"]
        if name == "shape":
            assert evidence["cached_full_multiset_equal"] and not evidence["cached_only"]
        else:
            assert not evidence["cached_full_multiset_equal"] and len(evidence["cached_only"]) == 1
            assert evidence["cached_only"][0][:2] == [3785, 27]
    saved = static["probes"]["shape"]["builds"][sha]
    proc = subprocess.run(
        saved["command"], cwd=saved["cwd"], env=env, encoding="utf-8",
        errors="replace", capture_output=True, timeout=120
    )
    assert proc.returncode == saved["exit"] and not proc.stderr.strip(), (sha, proc.stderr)
    payload = json.loads(proc.stdout)
    diagnostics = [signature(d) for d in payload["generalDiagnostics"]]
    assert Counter(diagnostics) == Counter(map(tuple, saved["diagnostics"]))
    errors = [d for d in diagnostics if d[4] == "error"]
    assert Counter((d[0], d[5]) for d in errors) == Counter({
        (10, "reportCallIssue"): 1, (10, "reportArgumentType"): 1,
        (13, "reportCallIssue"): 1, (13, "reportArgumentType"): 1,
        (17, "reportCallIssue"): 1, (17, "reportArgumentType"): 1,
        (18, "reportCallIssue"): 1, (18, "reportArgumentType"): 1,
        (24, "reportAttributeAccessIssue"): 1, (25, "reportAttributeAccessIssue"): 1,
    })
    out["versions"][sha] = {
        "command": saved["command"], "cwd": saved["cwd"], "virtual_env": str(venv),
        "exit": proc.returncode, "diagnostics": diagnostics, "matches_coordinator": True,
    }
    print(sha, "probe diagnostics", len(diagnostics))

for record in records.values():
    file_name = "basic" if record["file"].endswith("basic.py") else "shape"
    for index, sha in enumerate(versions):
        run = static["files"][file_name]["builds"][sha]
        old = index < (4 if record["id"] in (3441, 3458) else 2)
        expected = record["old"] if old else record["new"]
        matches = [
            d for d in run["same_line"][str(record["line"])]
            if d[:2] == [record["line"], record["col"]]
            and d[4] == "error" and d[-1] == expected.replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(matches) == 1
        assert run["same_line"][str(record["line"])] == run["cached_same_line"][str(record["line"])]
assert len(runtime["original_tests"]) == 4 and set(runtime["original_tests"].values()) == {"passed"}
assert runtime["constructed_controls"]["numpy_product_with_none"]["type"] == "TypeError"
out["recommendation"] = {"3441": "expected", "3458": "expected", "3442": "undetermined", "3457": "undetermined"}
out["runtime_uses_different_dependencies"] = True
path = here / "pytensor-prod-item-independent-assessment.json"
path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", path)
