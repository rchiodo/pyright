import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp\base\projects\openlibrary")
venv = root.parent / "_openlibrary_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
sweeps = Path(r"Q:\src\primer-cmp\sweep")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
hook = here / "mypy_import_overlay.js"
records = {r["id"]: r for r in json.loads((here / "verification.json").read_text(encoding="utf-8"))
           if r["id"] in (1259, 1260, 1261)}
assert set(records) == {1259, 1260, 1261}
revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert revision == "95e21d7884d8498b233565426182c6811ae526b9" and not status
groups = {
    "query": {
        "ids": [1259], "source": root / "openlibrary" / "api.py",
        "versions": ("a28cce407", "543798c27", "cd578624f", "2981f9f1c"),
        "variants": {
            "after_assignment": (
                "                result = self.query(q)\n",
                "                result = self.query(q); reveal_type(result)\n",
            ),
            "after_yield": (
                "                yield from result\n",
                "                yield from result; reveal_type(result)\n",
            ),
            "after_offset": (
                '                q["offset"] += len(result)\n',
                '                q["offset"] += len(result); reveal_type(result)\n',
            ),
            "external_consumer": (
                None,
                "\n\ndef _independent_query_probe(ol: OpenLibrary, q):\n"
                "    reveal_type(ol.query(q))\n",
            ),
        },
    },
    "dump": {
        "ids": [1260, 1261], "source": root / "openlibrary" / "data" / "dump.py",
        "versions": ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"),
        "variants": {
            "reveal": (
                "    data = read_tsv(cdump_file or sys.stdin, strip=False)\n",
                "    data = read_tsv(cdump_file or sys.stdin, strip=False); "
                "reveal_type(data); reveal_type(process(data)); reveal_type(next(process(data)))\n",
            ),
        },
    },
}
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def key(d):
    a, b = d["range"]["start"], d["range"]["end"]
    return (d["file"].replace("/", "\\").lower(), a["line"], a["character"], b["line"],
            b["character"], d["severity"], d.get("rule"), d["message"])


result = {"fixture": str(root), "revision": revision, "status": status, "groups": {}}
for group_name, group in groups.items():
    source = group["source"]
    raw = source.read_bytes()
    text = raw.decode("utf-8")
    overlays = {}
    for kind, (before, after) in group["variants"].items():
        if before is None:
            content = text + after
        else:
            assert text.count(before) == 1, (group_name, kind)
            content = text.replace(before, after)
        path = here / f"openlibrary-{group_name}-{kind}-independent-overlay.py"
        path.write_text(content, encoding="utf-8")
        overlays[kind] = path
    group_result = {"ids": group["ids"], "source": str(source),
                    "source_sha256": hashlib.sha256(raw).hexdigest(),
                    "overlays": {k: {"path": str(v), "sha256": hashlib.sha256(v.read_bytes()).hexdigest()}
                                 for k, v in overlays.items()}, "runs": {}}
    for index, sha in enumerate(group["versions"]):
        snapshot = snapshots / sha
        entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
        runs = {}
        for kind in ("original", *overlays):
            js = (
                f"require({json.dumps(str(entry))}).main()"
                if kind == "original" else
                f"require({json.dumps(str(hook))})({json.dumps(str(snapshot))},"
                f"{json.dumps({'source': {'path': str(source), 'replacement': str(overlays[kind])}})})"
            )
            command = [str(node), "-e", js, "--", "--outputjson",
                       "--typeshedpath", str(snapshot / "typeshed"), "--project", str(root), str(source)]
            proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", capture_output=True, timeout=300)
            assert proc.returncode in (0, 1), (group_name, sha, kind, proc.returncode, proc.stderr)
            if kind == "original":
                assert not proc.stderr
            else:
                assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
                reads = [item for line in proc.stderr.splitlines()
                         for item in json.loads(line.removeprefix("IMPORT_AUDIT "))]
                assert any(item["name"] == "source" and item["target"] and item["replaced"] for item in reads)
            payload = json.loads(proc.stdout)
            assert payload["summary"]["filesAnalyzed"] == 1
            runs[kind] = {"command": command, "cwd": str(root), "exit_code": proc.returncode,
                          "summary": payload["summary"], "diagnostics": payload["generalDiagnostics"]}
        original = runs["original"]["diagnostics"]
        original_counter = Counter(map(key, original))
        for kind in overlays:
            diagnostics = runs[kind]["diagnostics"]
            ordinary = [d for d in diagnostics if d["severity"] != "information"]
            ordinary_counter = Counter(map(key, ordinary))
            lost, added = original_counter - ordinary_counter, ordinary_counter - original_counter
            runs[kind]["lost_original"] = [next(d for d in original if key(d) == k) for k in lost.elements()]
            runs[kind]["added_ordinary"] = [next(d for d in ordinary if key(d) == k) for k in added.elements()]
            runs[kind]["preserves_ordinary"] = not lost and not added
            runs[kind]["reveals"] = [d["message"] for d in diagnostics if d["severity"] == "information"]
        sweep = sweeps / sha / "openlibrary.json"
        if sweep.exists():
            cached = json.loads(sweep.read_text(encoding="utf-8-sig"))
            cached = [d for d in cached["generalDiagnostics"] if Path(d["file"]).resolve() == source.resolve()]
            assert Counter(map(key, cached)) == original_counter, (group_name, sha)
            runs["matches_cached_sweep"] = True
        else:
            runs["matches_cached_sweep"] = None
        for ident in group["ids"]:
            record = records[ident]
            located = [d for d in original if d["range"]["start"] ==
                       {"line": record["line"] - 1, "character": record["col"] - 1}
                       and d["message"] == record["new"]]
            assert len(located) == (index >= 2), (group_name, ident, sha)
        group_result["runs"][sha] = runs
        print(group_name, sha, "original", len(original),
              {k: (runs[k]["preserves_ordinary"], runs[k]["reveals"]) for k in overlays}, flush=True)
    parent = Counter(map(key, group_result["runs"][group["versions"][1]]["original"]["diagnostics"]))
    changed = Counter(map(key, group_result["runs"][group["versions"][2]]["original"]["diagnostics"]))
    assert not (parent - changed) and sum((changed - parent).values()) == len(group["ids"])
    assert {k[-1] for k in changed - parent} == {records[i]["new"] for i in group["ids"]}
    group_result["parent_to_change_exactly_ids"] = True
    result["groups"][group_name] = group_result
    assert hashlib.sha256(source.read_bytes()).hexdigest() == group_result["source_sha256"]
    (here / "openlibrary-independent-static.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
assert status == subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
print("Independently replayed original Open Library endpoints and measured overlay effects.")
