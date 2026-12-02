import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp\base\projects\spark")
venv = root.parent / "_spark_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
sweeps = Path(r"Q:\src\primer-cmp\sweep")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
hook = here / "mypy_import_overlay.js"
source = root / "python" / "pyspark" / "pandas" / "tests" / "series" / "test_datetime.py"
probe = here / "spark_datetime_arithmetic_probe.py"
overlay = here / "spark-datetime-arithmetic-overlay.py"
text = source.read_text(encoding="utf-8")
before_timestamp = "    def test_timestamp_subtraction(self):\n        pdf = self.pdf1"
after_timestamp = (
    before_timestamp
    + '; reveal_type(pdf["start_date"]); reveal_type(pd.Timestamp("2013-3-11 21:45:00")'
    + ' - pdf["start_date"]); reveal_type(np.timedelta64(1, "s"))'
)
before_date = "    def test_date_subtraction(self):\n        pdf = self.pdf1"
after_date = (
    before_date + '; reveal_type(pdf["end_date"].dt.date); reveal_type(pdf["start_date"].dt.date);'
    + ' reveal_type(datetime.date(2012, 1, 1))'
)
assert text.count(before_timestamp) == text.count(before_date) == 1
overlay.write_text(text.replace(before_timestamp, after_timestamp).replace(before_date, after_date), encoding="utf-8")
hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, probe, overlay)}
revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert revision == "0bcfe02d3cad22a9fd4c22a48cf0ae346498dffe" and not status
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        str(Path(diagnostic["file"]).resolve()).lower(), a["line"] + 1, a["character"] + 1,
        b["line"] + 1, b["character"] + 1, diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def run(sha, kind):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    spec = {"source": {"path": str(source), "replacement": str(overlay)}}
    js = (
        f"require({json.dumps(str(hook))})({json.dumps(str(snapshot))},{json.dumps(spec)})"
        if kind == "overlay" else f"require({json.dumps(str(entry))}).main()"
    )
    command = [
        str(node), "-e", js, "--", "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
        "--project", str(root), str(probe if kind == "probe" else source),
    ]
    proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", errors="replace",
                          capture_output=True, timeout=180)
    assert proc.returncode in (0, 1), (sha, kind, proc.returncode, proc.stderr)
    if kind == "overlay":
        assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
        reads = [item for line in proc.stderr.splitlines()
                 for item in json.loads(line.removeprefix("IMPORT_AUDIT "))]
        assert {item["name"] for item in reads if item["target"] and item["replaced"]} == {"source"}
    else:
        assert not proc.stderr, proc.stderr
        reads = []
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    return {"command": command, "cwd": str(root), "exit": proc.returncode,
            "diagnostics": list(map(signature, payload["generalDiagnostics"])), "reads": reads}


result = {"fixture": str(root), "revision": revision, "status": status, "hashes": hashes, "versions": {}}
for sha in ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c"):
    data = {kind: run(sha, kind) for kind in ("original", "overlay", "probe")}
    original = Counter(map(tuple, data["original"]["diagnostics"]))
    ordinary = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    cache = (here / "spark-datetimes-parent-replay.json" if sha == "e4967c79c"
             else sweeps / sha / "spark.json")
    cached = json.loads(cache.read_text(encoding="utf-8"))
    cached_items = Counter(signature(d) for d in cached["generalDiagnostics"]
                           if Path(d["file"]).resolve() == source.resolve())
    data["cache"] = {
        "path": str(cache), "files_analyzed": cached["summary"]["filesAnalyzed"],
        "complete_multiset_equal": original == cached_items,
        "cached_only": list((cached_items - original).elements()),
        "selected_only": list((original - cached_items).elements()),
    }
    data["overlay_ordinary_equal"] = original == ordinary
    data["overlay_lost"] = list((original - ordinary).elements())
    data["overlay_added"] = list((ordinary - original).elements())
    result["versions"][sha] = data
    print(sha, "original", sum(original.values()), "matches cache", data["cache"]["complete_multiset_equal"],
          "overlay", data["overlay_ordinary_equal"], "probe", len(data["probe"]["diagnostics"]), flush=True)
    (here / "spark-datetime-arithmetic-static.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
assert hashes == {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, probe, overlay)}
assert status == subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
