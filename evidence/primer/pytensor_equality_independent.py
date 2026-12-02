import json
import os
import subprocess
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
audit = json.loads((coordinator / "pytensor-equality-audit.json").read_text(encoding="utf-8"))
static = json.loads((coordinator / "pytensor-equality-static.json").read_text(encoding="utf-8"))
runtime = json.loads((coordinator / "pytensor-equality-runtime.json").read_text(encoding="utf-8"))
versions = ("a28cce407", "a437ed124", "b059e5b85", "2981f9f1c")
target_ids = {3468, 3469}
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
    "immediate_parent_built": False,
}
for sha in versions:
    evidence = static["builds"][sha]
    assert evidence["cached_full_multiset_equal"] and not evidence["cached_only"] and not evidence["selected_only"]
    assert evidence["overlay_preserves_all_ordinary_diagnostics"]
    assert not evidence["ordinary_missing"] and not evidence["ordinary_extra"]
    assert not evidence["overlay_extra_diagnostics"] and not evidence["missing_reveals"]
    for record in records.values():
        expected = record["old"] if sha in versions[:2] else record["new"]
        matches = [
            d for d in evidence["same_line"][str(record["line"])]
            if d[:2] == [record["line"], record["col"]]
            and d[4:6] == ["error", "reportIncompatibleMethodOverride"]
            and d[-1] == expected.replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(matches) == 1
        assert evidence["same_line"][str(record["line"])] == evidence["cached_same_line"][str(record["line"])]
    saved = static["probes"]["equality"]["builds"][sha]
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
        (11, "reportAssignmentType"): 1, (12, "reportAttributeAccessIssue"): 2,
        (19, "reportAssignmentType"): 1, (20, "reportAttributeAccessIssue"): 2,
        (25, "reportAssignmentType"): 1, (26, "reportAttributeAccessIssue"): 1,
    })
    for line in (9, 10, 18):
        types = [d[-1] for d in diagnostics if d[0] == line and d[4] == "information"]
        assert len(types) == 1 and "numpy.bool[builtins.bool]" in types[0] and "Unknown" in types[0]
        assert (" | Any | " in types[0]) == (sha not in versions[:2])
    out["versions"][sha] = {
        "command": saved["command"], "cwd": saved["cwd"], "virtual_env": str(venv),
        "exit": proc.returncode, "diagnostics": diagnostics, "matches_coordinator": True,
    }
    print(sha, "probe diagnostics", len(diagnostics))

assert len(runtime["original_tests"]) == 145 and set(runtime["original_tests"].values()) == {"passed"}
assert runtime["original_return_types"]["signature_eq numpy.bool"] == 52
assert runtime["original_return_types"]["signature_eq builtins.bool"] == 94
assert static["immediate_parent"].startswith("e80c92027")
assert len(static["parent_delta"]) == 2
out["recommendation"] = "expected message-detail changes within exercised contracts"
out["added_any_not_fully_explained"] = True
out["runtime_uses_different_dependencies"] = True
path = here / "pytensor-equality-independent-assessment.json"
path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", path)
