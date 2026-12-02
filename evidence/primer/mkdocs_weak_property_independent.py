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
audit = json.loads((coordinator / "mkdocs-weak-property-audit.json").read_text(encoding="utf-8"))
saved = json.loads((coordinator / "mkdocs-weak-property-static.json").read_text(encoding="utf-8"))
ids = {248, 249, 250}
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
venv = Path(saved["venv"])
env = dict(os.environ)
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
        str(Path(diagnostic["file"]).resolve()).lower(),
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {"ids": sorted(ids), "versions": {}}
for sha, build in saved["builds"].items():
    results = out["versions"][sha] = {}
    for kind in ("original", "overlay", "probe"):
        previous = build[kind]
        proc = subprocess.run(
            previous["command"], cwd=previous["cwd"], env=env, encoding="utf-8",
            errors="replace", capture_output=True, timeout=180,
        )
        assert proc.returncode == previous["exit"]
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
    assert original == Counter(map(signature, cached["generalDiagnostics"]))
    assert original == Counter(d for d in results["overlay"]["diagnostics"] if d[5] != "information")
    for record in records.values():
        expected = record["old"] if sha in ("a28cce407", "bd343ad2a") else record["new"]
        hits = [
            d for d in original if d[0].endswith(record["file"].replace("/", "\\").lower())
            and d[1:3] == (record["line"], record["col"])
            and d[-1] == expected.replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == 1, (sha, record["id"])
    print(sha, "original, overlay and descriptor probe match", flush=True)

before = Counter(out["versions"]["bd343ad2a"]["original"]["diagnostics"])
after = Counter(out["versions"]["b57fefae2"]["original"]["diagnostics"])
removed, added = before - after, after - before
assert sum(removed.values()) == sum(added.values()) == 3
assert {(d[1], d[2]) for d in removed} == {(75, 31), (186, 40), (190, 29)}
assert {(d[1], d[2]) for d in added} == {(75, 31), (186, 40), (190, 29)}
assert all(
    old[:7] == new[:7]
    for old in removed for new in added if old[:3] == new[:3]
)
assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
           for path, digest in saved["hashes"].items())
assert subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True) == status
out["all_original_files_match_cached_sweeps"] = True
out["all_overlays_preserve_original_diagnostics"] = True
out["parent_commit_delta_exactly_three_message_replacements"] = True
(here / "mkdocs-weak-property-independent-assessment.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Saved independently reconciled MkDocs assessment.")
