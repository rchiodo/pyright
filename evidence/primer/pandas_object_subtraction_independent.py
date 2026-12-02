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
source = root / "tests" / "test_timefuncs.py"
stub = root / "pandas-stubs" / "core" / "series.pyi"
probe = other / "pandas_stubs_object_subtraction_probe.py"
coordinator = json.loads((other / "pandas-stubs-object-subtraction-static.json").read_text(encoding="utf-8"))
versions = ("a28cce407", "7104312c0", "361c8ffc3", "e4967c79c", "a07bbdeae", "2981f9f1c")
hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, stub, probe)}
assert hashes == coordinator["hashes"]
revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
assert revision == coordinator["revision"] == "75ca4afe808084c1e41659bf91564fd0efb5bbec"
assert status == coordinator["status"] == ""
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
    spec = {"source": {"path": str(source), "replacement": coordinator["overlay"]}}
    js = (
        f"require({json.dumps(str(hook))})({json.dumps(str(snapshot))},{json.dumps(spec)})"
        if kind == "overlay" else f"require({json.dumps(str(entry))}).main()"
    )
    command = [
        str(node), "-e", js, "--", "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
        "--project", str(root), str(probe if kind == "probe" else source),
    ]
    proc = subprocess.run(
        command, cwd=root, env=env, encoding="utf-8", errors="replace", capture_output=True, timeout=180
    )
    assert proc.returncode in (0, 1)
    if kind == "overlay":
        assert all(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
        reads = [
            item for line in proc.stderr.splitlines()
            for item in json.loads(line.removeprefix("IMPORT_AUDIT "))
        ]
        assert {item["name"] for item in reads if item["target"] and item["replaced"]} == {"source"}
    else:
        assert not proc.stderr, proc.stderr
        reads = []
    payload = json.loads(proc.stdout)
    assert payload["summary"]["filesAnalyzed"] == 1
    diagnostics = list(map(signature, payload["generalDiagnostics"]))
    expected = coordinator["builds"][sha][kind]["diagnostics"]
    assert Counter(diagnostics) == Counter(map(tuple, expected)), (sha, kind)
    return {
        "command": command, "cwd": str(root), "exit": proc.returncode,
        "diagnostics": diagnostics, "reads": reads, "matches_coordinator_complete_multiset": True,
    }


result = {"id": 1524, "fixture": str(root), "revision": revision, "hashes": hashes, "versions": {}}
for sha in versions:
    data = {kind: run(sha, kind) for kind in ("original", "overlay", "probe")}
    ordinary = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert ordinary == Counter(map(tuple, data["original"]["diagnostics"]))
    items = data["probe"]["diagnostics"]
    infos = {d[7] for d in items if d[5] == "information"}
    errors = {(d[1], d[6]) for d in items if d[5] == "error"}
    typ = "Any" if sha in versions[:2] else "Series[Any]" if sha in versions[2:4] else "Series[Timestamp]"
    assert f'Type of "s4 - td1" is "{typ}"' in infos
    assert 'Type of "value - delta" is "Series[Timestamp]"' in infos
    assert 'Type of "value - delta" is "Series[Timedelta]"' in infos
    assert (50, "reportOperatorIssue") in errors
    assert (41, "reportAssertTypeFailure") not in errors
    assert (46, "reportAssertTypeFailure") not in errors
    assert (66, "reportAttributeAccessIssue") not in errors
    if sha in versions[-2:]:
        assert (75, "reportAssignmentType") in errors
        assert (78, "reportReturnType") in errors
        assert (76, "reportAssertTypeFailure") not in errors
    else:
        assert (75, "reportAssignmentType") not in errors
        assert (78, "reportReturnType") not in errors
        assert (76, "reportAssertTypeFailure") in errors
    result["versions"][sha] = data
    print(sha, "all independent multisets and static controls reproduced", flush=True)

def counts(sha):
    return Counter(map(tuple, result["versions"][sha]["original"]["diagnostics"]))


first_removed = counts("7104312c0") - counts("361c8ffc3")
first_added = counts("361c8ffc3") - counts("7104312c0")
final_removed = counts("e4967c79c") - counts("a07bbdeae")
final_added = counts("a07bbdeae") - counts("e4967c79c")
assert sum(first_removed.values()) == sum(first_added.values()) == sum(final_removed.values()) == 1
assert not final_added
old, middle, last = next(iter(first_removed)), next(iter(first_added)), next(iter(final_removed))
assert old[:7] == middle[:7] == last[:7]
assert old[1:3] == (1759, 13) and old[5:7] == ("error", "reportAssertTypeFailure")
assert old[7].endswith('received "Any"')
assert middle[7] == last[7] and last[7].endswith('received "Series[Any]"')
assert hashes == {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, stub, probe)}
assert status == subprocess.check_output(["git", "-C", str(root), "--no-pager", "status", "--short"], text=True)
result["original_message_transition"] = {"old": old, "middle": middle, "removed": last}
result["disappearance_commit"] = "a07bbdeae"
result["disappearance_parent"] = "e4967c79c"
(here / "pandas-object-subtraction-independent-static.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
