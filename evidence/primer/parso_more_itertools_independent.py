from collections import Counter
import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")
records = {r["id"]: r for r in json.loads((here / "attributed.json").read_text(encoding="utf-8"))}
cases = (
    ("parso", "parso-tuple-audit.json", 7, "e55d93481", "e6d4bda98"),
    ("more-itertools", "more-itertools-nested-map-audit.json", 0, "bcdd89225", "3c6d80ab9"),
)


def key(d):
    a, b = d["range"]["start"], d["range"]["end"]
    return (
        str(Path(d["file"]).resolve()).lower(), a["line"] + 1, a["character"] + 1,
        b["line"] + 1, b["character"] + 1, d["severity"], d.get("rule"),
        d["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


result = {}
for project, audit_name, identifier, parent, commit in cases:
    audit = json.loads((other / audit_name).read_text(encoding="utf-8"))
    venv = projects / f"_{project}_venv"
    env = dict(os.environ)
    env.update({
        "VIRTUAL_ENV": str(venv), "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192", "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    result[project] = {}
    for name in ("original", "probe"):
        result[project][name] = {}
        for sha, old in audit["static"][name].items():
            run = subprocess.run(old["command"], cwd=old["cwd"], env=env, capture_output=True, encoding="utf-8")
            assert run.returncode in (0, 1) and not run.stderr, (project, name, sha, run.stderr)
            output = json.loads(run.stdout)
            ds = output["generalDiagnostics"]
            assert Counter(map(key, ds)) == Counter(map(key, old["diagnostics"])), (project, name, sha)
            if old["diagnostics_match_cached_sweep"] is not None:
                assert old["diagnostics_match_cached_sweep"]
            result[project][name][sha] = {
                "command": old["command"], "cwd": old["cwd"], "exit": run.returncode,
                "diagnostics": ds, "matches_coordinator_complete_multiset": True,
                "coordinator_matches_cached_sweep": old["diagnostics_match_cached_sweep"],
            }
    original = result[project]["original"]
    removed = Counter(map(key, original[parent]["diagnostics"])) - Counter(map(key, original[commit]["diagnostics"]))
    added = Counter(map(key, original[commit]["diagnostics"])) - Counter(map(key, original[parent]["diagnostics"]))
    r = records[identifier]
    assert r["kind"] == "changed" and r["proj"] == project and r["attr"] == commit
    expected = []
    for side, sha in (("old", parent), ("new", commit)):
        matched = [
            d for d in original[sha]["diagnostics"]
            if d["range"]["start"] == {"line": r["line"] - 1, "character": r["col"] - 1}
            and d["severity"] == r[side + "_sev"] and d.get("rule") == r[side + "_rule"]
            and d["message"].replace("\N{NO-BREAK SPACE}", " ") == r[side].replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(matched) == 1, (project, side, matched)
        expected.append(Counter([key(matched[0])]))
    assert (removed, added) == tuple(expected), (project, removed, added)
    result[project]["parent_commit_delta_exactly_selected_id"] = identifier
    print(project, "selected-file parent/commit delta matched", identifier, flush=True)

(here / "parso-more-itertools-independent-static.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Independently replayed Parso and more-itertools files and controls.")
