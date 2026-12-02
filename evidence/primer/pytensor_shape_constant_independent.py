import json
import os
import subprocess
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
audit = json.loads((coordinator / "pytensor-shape-constant-audit.json").read_text(encoding="utf-8"))
static = json.loads((coordinator / "pytensor-remaining-static.json").read_text(encoding="utf-8"))
versions = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
target_ids = {3455, 3456, 3466, 3467}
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


output = {
    "ids": sorted(target_ids),
    "versions": {},
    "ordinary_selected_file_diagnostics_reused_from_coordinator": True,
    "independent_guard_probe_replayed": True,
}
for sha in versions:
    for name in ("specify_shape", "static_shape"):
        evidence = static["files"][name]["builds"][sha]
        assert evidence["cached_full_multiset_equal"]
        assert evidence["overlay_preserves_all_ordinary_diagnostics"]
        assert not evidence["cached_only"] and not evidence["selected_only"]
        assert not evidence["ordinary_missing"] and not evidence["ordinary_extra"]
        assert not evidence["overlay_extra_diagnostics"]
    for r in records.values():
        site = f'{r["file"]}:{r["line"]}'
        expected = r["old"] if sha in versions[:2] else r["new"]
        hits = [
            d for d in audit["site_diagnostics"][sha][site]
            if d["range"]["start"]["character"] + 1 == r["col"]
            and d["message"] == expected
            and d["severity"] == "error"
            and d["rule"] == "reportArgumentType"
        ]
        assert len(hits) == 1, (sha, r["id"])
    saved = static["probes"]["guard"]["builds"][sha]
    proc = subprocess.run(
        saved["command"], cwd=saved["cwd"], env=env, capture_output=True,
        encoding="utf-8", errors="replace", timeout=120
    )
    assert proc.returncode == saved["exit"] and not proc.stderr.strip(), (sha, proc.stderr)
    payload = json.loads(proc.stdout)
    diagnostics = [signature(d) for d in payload["generalDiagnostics"]]
    assert Counter(diagnostics) == Counter(map(tuple, saved["diagnostics"]))
    errors = [d for d in diagnostics if d[4] == "error"]
    assert Counter(d[0] for d in errors) == Counter({18: 2, 30: 2})
    assert all(d[5] == "reportArgumentType" for d in errors)
    narrowed = "Unknown | ndarray[Unknown, Unknown]" if sha in versions[:2] else "Unknown"
    for line in (16, 25):
        assert any(d[0] == line and d[4] == "information" and d[-1].endswith(f'is "{narrowed}"')
                   for d in diagnostics)
    for line in (17, 26, 29):
        assert any(d[0] == line and d[4] == "information" and d[-1].endswith('is "Unknown"')
                   for d in diagnostics)
    assert any(d[0] == 28 and d[4] == "information" and "ndarray" in d[-1] for d in diagnostics)
    output["versions"][sha] = {
        "command": saved["command"], "cwd": saved["cwd"], "virtual_env": str(venv),
        "exit": proc.returncode, "diagnostics": diagnostics, "matches_coordinator": True,
    }
    print(sha, "guard diagnostics", len(diagnostics))

runtime = audit["runtime"]
assert len(runtime["original_tests"]) == 6 and set(runtime["original_tests"].values()) == {"passed"}
assert runtime["shape_controls"]["static_shape_none_constant_error"]["type"] == "TypeError"
output["runtime_versions_differ_from_primer"] = True
output["conclusion"] = "undetermined; changed detail, with no established new missed error"
path = here / "pytensor-shape-constant-independent-assessment.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", path)
