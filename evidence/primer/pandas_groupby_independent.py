import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
audit = json.loads((coordinator / "pandas-groupby-audit.json").read_text(encoding="utf-8"))
static = json.loads((coordinator / "pandas-groupby-static.json").read_text(encoding="utf-8"))
individual = json.loads((coordinator / "pandas-groupby-individual.json").read_text(encoding="utf-8"))
runtime = json.loads((coordinator / "pandas-groupby-runtime.json").read_text(encoding="utf-8"))
ids = set(range(1525, 1531))
records = {
    item["id"]: item
    for item in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in ids
}
assert set(records) == ids == {item["id"] for item in audit["records"]}
for record in audit["records"]:
    assert all(record[key] == records[record["id"]][key] for key in
               ("id", "proj", "file", "line", "col", "attr", "kind", "old", "new", "attribution"))
for path_key, hash_key in (
    ("target", "sha256"), ("overlay", "overlay_sha256"),
    ("probe", "probe_sha256"), ("witness", "witness_sha256"),
):
    assert hashlib.sha256(Path(static[path_key]).read_bytes()).hexdigest() == static[hash_key]
assert static["fixture_revision"] == individual["fixture_revision"] == runtime["fixture_revision"]
assert static["sha256"] == individual["target_sha256"] == runtime["target_sha256"]
env = dict(os.environ)
venv = Path(static["venv"])
env["VIRTUAL_ENV"] = str(venv)
env["PATH"] = str(venv / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def rerun(saved, overlay):
    proc = subprocess.run(
        saved["command"], cwd=saved["cwd"], env=env, encoding="utf-8",
        errors="replace", capture_output=True, timeout=180,
    )
    unexpected = [line for line in proc.stderr.splitlines() if not line.startswith("IMPORT_AUDIT ")]
    assert proc.returncode == saved["exit"] and not unexpected, (proc.returncode, unexpected)
    if overlay:
        assert any(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
    return [signature(d) for d in json.loads(proc.stdout)["generalDiagnostics"]]


out = {"ids": sorted(ids), "versions": {}, "individual_overlays": {}}
versions = ("a28cce407", "74f48de21", "fbaf3ddc8", "2981f9f1c")
for index, sha in enumerate(versions):
    saved = static["builds"][sha]
    assert saved["cached_full_multiset_equal"] and saved["cached_count"] == (0 if index < 2 else 6)
    assert not saved["cached_only"] and not saved["selected_only"]
    results = {}
    for kind in ("original", "unsuppressed", "controls", "alias_witness"):
        previous = saved[kind]
        assert not previous["other_diagnostics"]
        diagnostics = rerun(previous, overlay=kind == "unsuppressed")
        assert Counter(diagnostics) == Counter(map(tuple, previous["diagnostics"])), (sha, kind)
        results[kind] = {
            "command": previous["command"], "cwd": previous["cwd"], "exit": previous["exit"],
            "diagnostics": diagnostics, "matches_coordinator_complete_multiset": True,
        }
    for record in records.values():
        hits = [
            d for d in results["original"]["diagnostics"]
            if d[:2] == (record["line"], record["col"]) and d[4:6] == (
                "error", "reportUnnecessaryTypeIgnoreComment"
            ) and d[-1] == record["new"].replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == int(index >= 2), (sha, record["id"], hits)
    assert Counter((d[0], d[5]) for d in results["alias_witness"]["diagnostics"] if d[4] == "error") == (
        Counter({(12, "reportOverlappingOverload"): 1}) if index < 2 else Counter()
    )
    out["versions"][sha] = results
    print(sha, "all four diagnostic multisets match", flush=True)

for site, data in individual["sites"].items():
    out["individual_overlays"][site] = {}
    for sha, previous in data["builds"].items():
        diagnostics = rerun(previous, overlay=True)
        saved_full = json.loads(Path(previous["stdout"]).read_text(encoding="utf-8"))
        assert Counter(diagnostics) == Counter(map(signature, saved_full["generalDiagnostics"]))
        at_site = [d for d in diagnostics if d[0] == int(site)]
        assert Counter(at_site) == Counter(map(signature, previous["diagnostics_at_site"]))
        assert len(at_site) == int(sha == "74f48de21")
        if at_site:
            assert at_site[0][5] == "reportOverlappingOverload"
        out["individual_overlays"][site][sha] = {
            "diagnostics_at_site": at_site, "matches_coordinator_complete_multiset": True,
            "command": previous["command"], "cwd": previous["cwd"], "exit": previous["exit"],
        }
    print("isolated ignore", site, "both builds match", flush=True)

parent = Counter(out["versions"]["74f48de21"]["original"]["diagnostics"])
commit = Counter(out["versions"]["fbaf3ddc8"]["original"]["diagnostics"])
assert not (parent - commit)
assert sorted(d[0] for d in (commit - parent).elements()) == [1327, 1375, 1399, 1423, 1447, 1471]
assert set(runtime["callable_witnesses"]) == {
    "scalar", "datetime", "timedelta", "period", "interval", "multiindex", "series"
}
assert all(case["result_type"] == "pandas.Series" and case["columns_exception"] == "AttributeError"
           for case in runtime["callable_witnesses"].values())
out["original_suppressions_make_callable_acceptance_preexisting"] = True
out["parent_commit_delta_exactly_six_new_ignore_warnings"] = True
out["coordinator_runtime_reused"] = True
(here / "pandas-groupby-independent-assessment.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Saved pandas groupby independent assessment.")
