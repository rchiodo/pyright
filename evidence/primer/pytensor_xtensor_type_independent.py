import json
import os
import subprocess
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
static = json.loads((coordinator / "pytensor-remaining-static.json").read_text(encoding="utf-8"))
file_replay = static["files"]["xtensor_type"]
probe_replay = static["probes"]["xtensor_type"]
versions = ("a28cce407", "a437ed124", "b059e5b85", "2981f9f1c")
venv = Path(static["venv"])
env = dict(os.environ)
env["VIRTUAL_ENV"] = str(venv)
env["PATH"] = str(venv / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
target_ids = {3472, 3473, 3474}
records = {
    r["id"]: r
    for r in json.loads((here / "attributed.json").read_text(encoding="utf-8"))
    if r["id"] in target_ids
}
assert set(records) == target_ids


def signature(diagnostic):
    start = diagnostic["range"]["start"]
    end = diagnostic["range"]["end"]
    return (
        start["line"] + 1,
        start["character"] + 1,
        end["line"] + 1,
        end["character"] + 1,
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def run(saved):
    proc = subprocess.run(
        saved["command"],
        cwd=saved["cwd"],
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert proc.returncode == saved["exit"], (saved["command"], proc.returncode, proc.stderr)
    assert not proc.stderr.strip(), proc.stderr
    payload = json.loads(proc.stdout)
    return {
        "command": saved["command"],
        "cwd": saved["cwd"],
        "virtual_env": str(venv),
        "exit": proc.returncode,
        "summary": payload["summary"],
        "diagnostics": [signature(d) for d in payload["generalDiagnostics"]],
    }


output = {"ids": sorted(target_ids), "versions": {}, "immediate_parent_built": False}
for sha in versions:
    original = run(file_replay["builds"][sha]["original"])
    probe = run(probe_replay["builds"][sha])
    saved_original = Counter(map(tuple, file_replay["builds"][sha]["original"]["diagnostics"]))
    actual_original = Counter(map(tuple, original["diagnostics"]))
    assert actual_original == saved_original, (
        sha, "original", list((actual_original - saved_original).elements())[:3],
        list((saved_original - actual_original).elements())[:3]
    )
    saved_probe = Counter(map(tuple, probe_replay["builds"][sha]["diagnostics"]))
    actual_probe = Counter(map(tuple, probe["diagnostics"]))
    assert actual_probe == saved_probe, (
        sha, "probe", list((actual_probe - saved_probe).elements())[:3],
        list((saved_probe - actual_probe).elements())[:3]
    )
    for r in records.values():
        hits = [
            d for d in original["diagnostics"]
            if d[:2] == (r["line"], r["col"])
            and d[4:6] == ("error", "reportAttributeAccessIssue")
            and d[-1] == r["old"].replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == (1 if sha in versions[:2] else 0), (sha, r["id"], hits)
    errors = [d for d in probe["diagnostics"] if d[4] == "error"]
    assert len([d for d in errors if d[0] in (9, 10, 11, 17, 18, 19)]) == (
        6 if sha in versions[:2] else 0
    )
    assert len([d for d in errors if d[0] in (23, 24, 25)]) == 3
    assert all(d[5] == "reportAttributeAccessIssue" for d in errors)
    output["versions"][sha] = {
        "original": original,
        "probe": probe,
        "matches_coordinator_complete_multisets": True,
    }
    print(sha, "original", len(original["diagnostics"]), "probe", len(probe["diagnostics"]))

parent = subprocess.check_output(
    ["git", "rev-parse", "b059e5b85^"], text=True
).strip()
assert parent.startswith("e80c92027")
changed = subprocess.check_output(
    ["git", "diff", "--name-only", "a437ed124", parent], text=True
).splitlines()
assert set(changed) == {
    "build/azuredevops/azure-pipelines-release.yml",
    "build/azuredevops/azure-pipelines.yml",
}
output["immediate_parent"] = parent
output["changes_from_replayed_predecessor"] = changed
path = here / "pytensor-xtensor-type-independent-replay.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", path)
