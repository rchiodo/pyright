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
audit = json.loads((coordinator / "related-overload-audit.json").read_text(encoding="utf-8"))
saved = json.loads((coordinator / "related-overload-static.json").read_text(encoding="utf-8"))
ids = {30, 38, 1265}
records = {
    item["id"]: item for item in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in ids
}
assert set(records) == ids == {item["id"] for item in audit["records"]}
immutable = ("id", "proj", "file", "line", "col", "attr", "kind", "old", "new", "attribution")
for record in audit["records"]:
    assert all(record[key] == records[record["id"]][key] for key in immutable)


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {"ids": sorted(ids), "projects": {}}
for project, data in saved["projects"].items():
    record = next(record for record in records.values() if record["proj"] == project)
    root = Path(data["fixture"])
    target = Path(data["target"])
    probe = Path(data["probe"])
    initial_status = subprocess.check_output(
        ["git", "-C", str(root), "--no-pager", "status", "--short"], text=True
    )
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    assert initial_status == data["fixture_status"] and revision == data["fixture_revision"]
    assert hashlib.sha256(target.read_bytes()).hexdigest() == data["target_sha256"]
    assert hashlib.sha256(probe.read_bytes()).hexdigest() == data["probe_sha256"]
    env = dict(os.environ)
    venv = root.parent / f"_{project}_venv"
    env["VIRTUAL_ENV"] = str(venv)
    env["PATH"] = str(venv / "Scripts") + os.pathsep + env["PATH"]
    env["NODE_OPTIONS"] = "--max-old-space-size=8192"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    versions = out["projects"][project] = {}
    for sha, build in data["builds"].items():
        versions[sha] = {}
        for kind, file in (("original", target), ("witness", probe)):
            previous = build[kind]
            proc = subprocess.run(
                previous["command"], cwd=previous["cwd"], env=env, encoding="utf-8",
                errors="replace", capture_output=True, timeout=180,
            )
            assert proc.returncode == previous["exit"] and not proc.stderr.strip(), (
                project, sha, kind, proc.returncode, proc.stderr
            )
            diagnostics = json.loads(proc.stdout)["generalDiagnostics"]
            relevant = [signature(d) for d in diagnostics if Path(d["file"]).resolve() == file.resolve()]
            other = [d for d in diagnostics if Path(d["file"]).resolve() != file.resolve()]
            assert Counter(relevant) == Counter(map(tuple, previous["diagnostics"])), (project, sha, kind)
            assert other == previous["other_diagnostics"], (project, sha, kind, other)
            if kind == "original":
                cached = json.loads(Path(build["cached_file"]).read_text(encoding="utf-8"))
                cached = [
                    signature(d) for d in cached["generalDiagnostics"]
                    if Path(d["file"]).resolve() == file.resolve()
                ]
                assert Counter(relevant) == Counter(cached)
                target_matches = [
                    d for d in relevant if d[:2] == (record["line"], record["col"])
                    and d[5] == "reportOverlappingOverload" and d[-1] == record["old"]
                ]
                assert len(target_matches) == int(sha in ("a28cce407", "74f48de21"))
            versions[sha][kind] = {
                "command": previous["command"], "cwd": previous["cwd"], "exit": previous["exit"],
                "diagnostics": relevant, "matches_coordinator_complete_multiset": True,
            }
        print(project, sha, "original and witness replay match cached evidence", flush=True)
    before = Counter(versions["74f48de21"]["original"]["diagnostics"])
    after = Counter(versions["fbaf3ddc8"]["original"]["diagnostics"])
    removed = list((before - after).elements())
    assert len(removed) == 1 and removed[0][:2] == (record["line"], record["col"])
    assert removed[0][-1] == record["old"] and not (after - before)
    assert hashlib.sha256(target.read_bytes()).hexdigest() == data["target_sha256"]
    assert subprocess.check_output(
        ["git", "-C", str(root), "--no-pager", "status", "--short"], text=True
    ) == initial_status
out["all_original_files_match_cached_sweeps"] = True
out["all_exact_parent_commit_deltas_only_target_removals"] = True
out["streamlit_existing_pyproject_modification_preserved"] = True
(here / "related-overload-independent-assessment.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Saved independently reconciled related overload assessment.")
