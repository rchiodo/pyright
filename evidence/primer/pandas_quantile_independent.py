import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\pandas-stubs")
venv = root.parent / "_pandas-stubs_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
hook = here / "mypy_import_overlay.js"
target = root / "tests" / "series" / "test_series.py"
witness = other / "pandas_stubs_quantile_witness.py"
minimal = here / "pandas_quantile_minimal.py"
coordinator = json.loads((other / "pandas-stubs-quantile-static.json").read_text(encoding="utf-8"))
originals = json.loads((here / "pandas-ndarray-independent-static.json").read_text(encoding="utf-8"))
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
assert hashlib.sha256(target.read_bytes()).hexdigest() == coordinator["file_sha256"]
assert hashlib.sha256(witness.read_bytes()).hexdigest() == coordinator["witness_sha256"]
assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == (
    "75ca4afe808084c1e41659bf91564fd0efb5bbec"
)
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert status == coordinator["status"] == ""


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
    spec = {"series": {"path": str(target), "replacement": coordinator["overlay"][str(target)]}}
    js = (
        f"require({json.dumps(str(hook))})({json.dumps(str(snapshot))},{json.dumps(spec)})"
        if kind == "overlay" else f"require({json.dumps(str(entry))}).main()"
    )
    source = {"overlay": target, "witness": witness, "minimal": minimal}[kind]
    command = [
        str(node), "-e", js, "--", "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
        "--project", str(root), str(source),
    ]
    proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", errors="replace",
                          capture_output=True, timeout=180)
    assert proc.returncode in (0, 1)
    if kind == "overlay":
        assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
        reads = [item for line in proc.stderr.splitlines()
                 for item in json.loads(line.removeprefix("IMPORT_AUDIT "))]
        assert any(item["target"] and item["replaced"] for item in reads)
    else:
        assert not proc.stderr, proc.stderr
        reads = []
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    diagnostics = list(map(signature, payload["generalDiagnostics"]))
    if kind != "minimal":
        expected = coordinator["builds"][sha][kind]["diagnostics"]
        assert Counter(diagnostics) == Counter(map(tuple, expected)), (sha, kind)
    return {"command": command, "cwd": str(root), "exit": proc.returncode, "diagnostics": diagnostics,
            "reads": reads, "matches_coordinator_complete_multiset": kind != "minimal"}


result = {"fixture": str(root), "fixture_revision": coordinator["revision"], "versions": {}}
for sha in ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c"):
    original = [d for d in originals["versions"][sha]["original"]["diagnostics"]
                if d[0] == str(target.resolve()).lower()]
    assert Counter(map(tuple, original)) == Counter(map(tuple, coordinator["builds"][sha]["original_diagnostics"]))
    result["versions"][sha] = {"original": original, **{kind: run(sha, kind)
                                for kind in ("overlay", "witness", "minimal")}}
    print(sha, "all independent original, overlay and witness multisets match", flush=True)
    print("minimal:", [(d[1], d[6], d[7].splitlines()[0]) for d in result["versions"][sha]["minimal"]["diagnostics"]])
assert hashlib.sha256(target.read_bytes()).hexdigest() == coordinator["file_sha256"]
assert hashlib.sha256(witness.read_bytes()).hexdigest() == coordinator["witness_sha256"]
assert status == subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
(here / "pandas-quantile-independent-static.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
