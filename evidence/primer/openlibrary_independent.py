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
audit = json.loads((coordinator / "openlibrary-typed-dict-audit.json").read_text(encoding="utf-8"))
saved = json.loads((coordinator / "openlibrary-typed-dict-static.json").read_text(encoding="utf-8"))
ids = {1254, 1255, 1256, 1257}
records = {
    item["id"]: item for item in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in ids
}
assert set(records) == ids == {item["id"] for item in audit["records"]}
immutable = ("id", "proj", "file", "line", "col", "attr", "kind", "old", "new", "attribution")
for record in audit["records"]:
    assert all(record[key] == records[record["id"]][key] for key in immutable)
for path, digest in saved["hashes"].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
root = Path(saved["fixture"])
revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert revision == saved["revision"] and status == saved["status"] == ""
env = dict(os.environ)
env["VIRTUAL_ENV"] = saved["venv"]
env["PATH"] = str(Path(saved["venv"]) / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic, overlay=False):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    filename = str(Path(diagnostic["file"]).resolve()).lower()
    start, end = a["line"] + 1, b["line"] + 1
    if overlay and filename.endswith(r"\openlibrary\catalog\utils\__init__.py"):
        start -= int(start > 113)
        end -= int(end > 113)
    return (
        filename, start, a["character"] + 1, end, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {"ids": sorted(ids), "versions": {}, "specification": "https://typing.python.org/en/latest/spec/typeddict.html"}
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
        diagnostics = [signature(d, overlay=kind == "overlay") for d in payload["generalDiagnostics"]]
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
        assert len(hits) == int(sha in ("a28cce407", "1d83ed0d0")), (sha, record["id"])
    print(sha, "original, overlay and probe match", flush=True)

before = Counter(out["versions"]["1d83ed0d0"]["original"]["diagnostics"])
after = Counter(out["versions"]["e73e6c209"]["original"]["diagnostics"])
removed, added = before - after, after - before
assert sum(removed.values()) == 4 and not added
assert {(d[1], d[2]) for d in removed} == {(251, 20), (113, 26), (115, 12), (115, 28)}
assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
           for path, digest in saved["hashes"].items())
assert subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True) == status
out["all_original_files_match_cached_sweeps"] = True
out["all_overlays_preserve_original_diagnostics"] = True
out["parent_commit_delta_exactly_four_removals"] = True
out["self_mutating_typeddict_subclass_not_inhabitant"] = True
(here / "openlibrary-independent-assessment.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
print("Saved independently reconciled Open Library assessment.")
