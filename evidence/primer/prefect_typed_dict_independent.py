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
audit = json.loads((coordinator / "prefect-typed-dict-audit.json").read_text(encoding="utf-8"))
saved = json.loads((coordinator / "prefect-typed-dict-static.json").read_text(encoding="utf-8"))
ids = {854, 855, 856, 857, 858, 867}
records = {
    item["id"]: item for item in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in ids
}
assert set(records) == ids == set(audit["ids"])
assert audit["parent"] == "56b24ee73e230dc4280278997047c58d37f032ec"
assert audit["commit"] == "0da1923409bba26b594ed7fd6652666e073861bb"
for path, digest in saved["hashes"].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
root = Path(saved["fixture"])
revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert revision == saved["revision"] and status == saved["status"] == " M pyproject.toml\n"
env = dict(os.environ)
env["VIRTUAL_ENV"] = saved["venv"]
env["PATH"] = str(Path(saved["venv"]) / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        str(Path(diagnostic["file"]).resolve()).lower(),
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {"ids": sorted(ids), "fixture_status": status, "versions": {}}
for sha, build in saved["builds"].items():
    results = out["versions"][sha] = {}
    for kind in ("original", "overlay", "probe"):
        previous = build[kind]
        proc = subprocess.run(
            previous["command"], cwd=previous["cwd"], env=env, encoding="utf-8",
            errors="replace", capture_output=True, timeout=180,
        )
        assert proc.returncode == previous["exit"], (sha, kind, proc.stderr)
        stderr = proc.stderr.splitlines()
        if kind == "overlay":
            assert len(stderr) == 1 and stderr[0].startswith("OVERLAY_READS ")
            reads = json.loads(stderr[0].removeprefix("OVERLAY_READS "))
            assert set(reads) == set(previous["overlay_reads"])
        else:
            assert not stderr, (sha, kind, stderr)
        payload = json.loads(proc.stdout)
        diagnostics = [signature(d) for d in payload["generalDiagnostics"]]
        assert Counter(diagnostics) == Counter(map(tuple, previous["diagnostics"])), (sha, kind)
        results[kind] = {
            "command": previous["command"], "cwd": previous["cwd"], "exit": previous["exit"],
            "diagnostics": diagnostics, "matches_coordinator_complete_multiset": True,
        }
    original = Counter(results["original"]["diagnostics"])
    cached = json.loads(Path(build["cached"]).read_text(encoding="utf-8"))
    targets = {str(Path(path).resolve()).lower() for path in saved["overlay"]}
    assert original == Counter(signature(d) for d in cached["generalDiagnostics"]
                               if str(Path(d["file"]).resolve()).lower() in targets)
    assert original == Counter(d for d in results["overlay"]["diagnostics"] if d[5] != "information")
    for record in records.values():
        hits = [
            d for d in original if d[0].endswith(record["file"].replace("/", "\\").lower())
            and d[1:3] == (record["line"], record["col"])
            and d[-1] == record["old"].replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == int(sha in ("a28cce407", "56b24ee73")), (sha, record["id"])
    print(sha, "original, overlay and probe match", flush=True)

before = Counter(out["versions"]["56b24ee73"]["original"]["diagnostics"])
after = Counter(out["versions"]["0da192340"]["original"]["diagnostics"])
removed, added = before - after, after - before
assert sum(removed.values()) == 6 and not added
assert {(d[1], d[2]) for d in removed} == {(75, 16), (76, 16), (103, 16), (104, 16), (105, 16), (81, 12)}
assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
           for path, digest in saved["hashes"].items())
assert subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True) == status
out["all_original_files_match_cached_sweeps"] = True
out["all_overlays_preserve_original_diagnostics"] = True
out["parent_commit_delta_exactly_six_removals"] = True
out["preexisting_pyproject_modification_preserved"] = True
(here / "prefect-typed-dict-independent-assessment.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("Saved independently reconciled Prefect assessment.")
