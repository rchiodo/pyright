import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\spark")
venv = root.parent / "_spark_venv"
sweeps = Path(r"Q:\src\primer-cmp\sweep")
records = {r["id"]: r for r in json.loads((here / "verification.json").read_text(encoding="utf-8"))}
where_timer = json.loads((other / "spark-where-timer-static.json").read_text(encoding="utf-8"))
tuple_regex = json.loads((other / "spark-tuple-regex-static.json").read_text(encoding="utf-8"))
misuse = json.loads((other / "spark-timer-misuse-static.json").read_text(encoding="utf-8"))
state_kafka = json.loads((other / "spark-state-kafka-static.json").read_text(encoding="utf-8"))
index = json.loads((other / "spark-index-difference-static.json").read_text(encoding="utf-8"))
timestamp_probe = json.loads((other / "spark-timestamp-probe-static.json").read_text(encoding="utf-8"))
assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == (
    "0bcfe02d3cad22a9fd4c22a48cf0ae346498dffe"
)
assert not subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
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


for group in sys.argv[1:]:
    if group in ("where", "timer"):
        ident = 3551 if group == "where" else 3556
        data = where_timer["files"][str(ident)]
        ids = [ident]
        versions = ("a28cce407", "7104312c0", "361c8ffc3", "2981f9f1c")
    elif group in ("tuple", "regex"):
        data = tuple_regex[group]
        ids = data["ids"]
        versions = (("a28cce407", "e55d93481", "e6d4bda98", "2981f9f1c") if group == "tuple"
                    else ("a28cce407", "4782fd89a", "cccd20199", "2981f9f1c"))
    elif group in ("state", "client", "kafka"):
        ident = {"state": 3499, "client": 3500, "kafka": 3557}[group]
        data = state_kafka[str(ident)]
        ids = [ident]
        versions = {
            "state": ("a28cce407", "6ecfcaf52", "d95fe63b7", "2981f9f1c"),
            "client": ("a28cce407", "b2df5a4fc", "3fa4803aa", "2981f9f1c"),
            "kafka": ("a28cce407", "361c8ffc3", "81d8253e1", "2981f9f1c"),
        }[group]
    elif group in ("index", "timestamp-probe"):
        raw = index if group == "index" else timestamp_probe
        ids = [3483] if group == "index" else []
        versions = (("a28cce407", "a437ed124", "b059e5b85", "2981f9f1c") if group == "index"
                    else ("a28cce407", "6ecfcaf52", "d95fe63b7", "2981f9f1c"))
        name = "spark-index-difference-overlay.py" if group == "index" else "spark-timestamp-probe-overlay.py"
        relative = (r"python\pyspark\pandas\indexes\base.py" if group == "index"
                    else r"python\pyspark\sql\streaming\state.py")
        data = {"source": str(root / relative), "source_sha256": raw["source_sha256"],
                "overlay": str(other / name), "overlay_sha256": raw["overlay_sha256"], "runs": raw["runs"]}
    elif group == "misuse":
        ids = []
        versions = ("a28cce407", "7104312c0", "361c8ffc3", "2981f9f1c")
        data = {
            "source": str(root / "python" / "pyspark" / "sql" / "tests" / "pandas" /
                          "streaming" / "test_tws_tester.py"),
            "source_sha256": misuse["source_sha256"],
            "overlay": str(other / "spark-timer-misuse-overlay.py"),
            "overlay_sha256": misuse["overlay_sha256"],
            "runs": misuse["runs"],
        }
    else:
        raise ValueError(group)
    source, overlay = Path(data["source"]), Path(data["overlay"])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == data["source_sha256"]
    assert hashlib.sha256(overlay.read_bytes()).hexdigest() == data["overlay_sha256"]
    output = {"ids": ids, "source": str(source), "source_sha256": data["source_sha256"],
              "overlay": str(overlay), "overlay_sha256": data["overlay_sha256"], "runs": {}}
    for sha in versions:
        expected = data["runs"][sha]
        run = {}
        for kind in ("original", "overlay"):
            command = expected[kind]["command"]
            proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", capture_output=True, timeout=300)
            assert proc.returncode in (0, 1), (group, sha, kind, proc.returncode, proc.stderr)
            if kind == "original":
                assert not proc.stderr, proc.stderr
            else:
                assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
                reads = [item for line in proc.stderr.splitlines()
                         for item in json.loads(line.removeprefix("IMPORT_AUDIT "))]
                assert any(item["name"] == "source" and item["target"] and item["replaced"] for item in reads)
            payload = json.loads(proc.stdout)
            assert payload["summary"]["filesAnalyzed"] == 1
            diagnostics = payload["generalDiagnostics"]
            expected_diagnostics = expected[kind]["result"]["generalDiagnostics"]
            assert Counter(map(key, diagnostics)) == Counter(map(key, expected_diagnostics)), (group, sha, kind)
            run[kind] = {"command": command, "cwd": str(root), "exit_code": proc.returncode,
                         "summary": payload["summary"], "diagnostics": diagnostics}
        original = run["original"]["diagnostics"]
        overlay_diagnostics = run["overlay"]["diagnostics"]
        ordinary = [d for d in overlay_diagnostics if d["severity"] != "information"]
        if group == "index":
            other_original = [d for d in original if d["range"]["start"]["line"] != 2096]
            other_overlay = [d for d in ordinary if d["range"]["start"]["line"] != 2096]
            assert Counter(map(key, other_original)) == Counter(map(key, other_overlay))
            target_original = [d for d in original if d["range"]["start"]["line"] == 2096]
            target_overlay = [d for d in ordinary if d["range"]["start"]["line"] == 2096]
            assert [(d["message"], d.get("rule"), d["severity"]) for d in target_original] == [
                (d["message"], d.get("rule"), d["severity"]) for d in target_overlay
            ]
        elif group == "timestamp-probe":
            overlay_missing = Counter(map(key, original)) - Counter(map(key, ordinary))
            overlay_added = Counter(map(key, ordinary)) - Counter(map(key, original))
            assert overlay_missing == Counter(map(key, expected["overlay_missing"]))
            assert overlay_added == Counter(map(key, expected["overlay_added"]))
        else:
            assert Counter(map(key, original)) == Counter(map(key, ordinary)), (group, sha)
        sweep_path = sweeps / sha / "spark.json"
        if sweep_path.exists():
            cached = json.loads(sweep_path.read_text(encoding="utf-8-sig"))
            cached = [d for d in cached["generalDiagnostics"] if Path(d["file"]).resolve() == source.resolve()]
            missing = Counter(map(key, cached)) - Counter(map(key, original))
            extra = Counter(map(key, original)) - Counter(map(key, cached))
            if group == "misuse":
                assert sum(missing.values()) == 0 and sum(extra.values()) == 10, (sha, missing, extra)
            else:
                assert not missing and not extra, (group, sha, missing, extra)
            missing_count, extra_count = sum(missing.values()), sum(extra.values())
        else:
            assert group == "client" and sha == "b2df5a4fc"
            missing_count = extra_count = None
        run["matches_handoff"] = True
        run["cached_missing"] = missing_count
        run["cached_extra"] = extra_count
        run["overlay_preserves_diagnostics"] = group != "timestamp-probe"
        run["reveals"] = [d["message"] for d in overlay_diagnostics if d["severity"] == "information"]
        assert run["reveals"] == expected["reveals"]
        output["runs"][sha] = run
        print(group, sha, "original", len(original), "cached extra", extra_count, flush=True)
    if ids:
        old = Counter(map(key, output["runs"][versions[1]]["original"]["diagnostics"]))
        new = Counter(map(key, output["runs"][versions[2]]["original"]["diagnostics"]))
        removed, added = old - new, new - old
        assert sum(added.values()) == sum(records[i]["new"] is not None for i in ids), (group, added)
        assert sum(removed.values()) == sum(records[i]["old"] is not None for i in ids), (group, removed)
        for ident in ids:
            r = records[ident]
            if r["new"] is not None:
                assert sum(count for sig, count in added.items()
                           if sig[1:3] == (r["line"] - 1, r["col"] - 1) and sig[-1] == r["new"]) == 1
            if r["old"] is not None:
                assert sum(count for sig, count in removed.items()
                           if sig[1:3] == (r["line"] - 1, r["col"] - 1) and sig[-1] == r["old"]) == 1
        output["parent_to_change_exactly_ids"] = True
    assert hashlib.sha256(source.read_bytes()).hexdigest() == data["source_sha256"]
    assert hashlib.sha256(overlay.read_bytes()).hexdigest() == data["overlay_sha256"]
    (here / f"spark-{group}-independent-static.json").write_text(
        json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("Independently replayed", group, flush=True)
