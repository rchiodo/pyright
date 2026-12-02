import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
root = Path(r"Q:\src\primer-cmp\base\projects\jax")
venv = root.parent / "_jax_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
hook = here / "mypy_import_overlay.js"
target = root / "jax" / "experimental" / "sparse" / "bcoo.py"
overlay = other / "jax-sparse" / "bcoo-overlay.py"
probe = other / "jax_sparse_probe.py"
probe_config = other / "jax-sparse" / "probe-config.json"
coordinator = json.loads((other / "jax-sparse-static.json").read_text(encoding="utf-8"))
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (target, probe)}
assert hashes == coordinator["hashes"]
assert subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip() == (
    "0ff57981f78f9bc57f395cd727d258d7288c5411"
)
assert subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True) == ""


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
    spec = {"bcoo": {"path": str(target), "replacement": str(overlay)}}
    js = (
        f"require({json.dumps(str(hook))})({json.dumps(str(snapshot))},{json.dumps(spec)})"
        if kind == "overlay" else f"require({json.dumps(str(entry))}).main()"
    )
    command = [
        str(node), "-e", js, "--", "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
        "--project", str(probe_config if kind == "probe" else root), str(probe if kind == "probe" else target),
    ]
    proc = subprocess.run(command, cwd=root, env=env, encoding="utf-8", errors="replace",
                          capture_output=True, timeout=180)
    assert proc.returncode in (0, 1)
    if kind == "overlay":
        assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
        reads = [json.loads(line.removeprefix("IMPORT_AUDIT ")) for line in proc.stderr.splitlines()]
        assert any(item["target"] and item["replaced"] for group in reads for item in group)
    else:
        assert not proc.stderr, proc.stderr
        reads = []
    diagnostics = list(map(signature, json.loads(proc.stdout)["generalDiagnostics"]))
    expected = coordinator["builds"][sha][kind]["diagnostics"]
    assert Counter(diagnostics) == Counter(map(tuple, expected)), (sha, kind)
    return {"command": command, "cwd": str(root), "exit": proc.returncode, "diagnostics": diagnostics,
            "reads": reads, "matches_coordinator_complete_multiset": True}


result = {"fixture": str(root), "fixture_revision": coordinator["revision"], "versions": {}}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    result["versions"][sha] = {kind: run(sha, kind) for kind in ("original", "overlay", "probe")}
    print(sha, "all independent original, overlay and probe multisets match", flush=True)
assert hashes == {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (target, probe)}
assert subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True) == ""
(here / "jax-sparse-independent-static.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
