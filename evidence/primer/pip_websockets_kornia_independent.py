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
    ("pip", "pip-hidden-redirect-audit.json", {
        "hidden_original": {13}, "hidden_probe": set(), "redirect_original": {25}, "redirect_probe": set(),
    }),
    ("websockets", "websockets-create-server-audit.json", {"original": {36, 37}, "probe": set()}),
    ("kornia", "kornia-enum-audit.json", {
        "3.11:original": {8}, "3.11:probe": set(), "3.12:original": set(), "3.12:probe": set(),
    }),
)


def key(d):
    a, b = d["range"]["start"], d["range"]["end"]
    return (
        str(Path(d["file"]).resolve()).lower(), a["line"] + 1, a["character"] + 1,
        b["line"] + 1, b["character"] + 1, d["severity"], d.get("rule"),
        d["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


result = {}
for project, audit_name, selected in cases:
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
    for name, ids in selected.items():
        versions = audit["static"][name]
        result[project][name] = {}
        for sha, old in versions.items():
            run = subprocess.run(old["command"], cwd=old["cwd"], env=env, capture_output=True, encoding="utf-8")
            assert run.returncode in (0, 1) and not run.stderr, (project, name, sha, run.returncode, run.stderr)
            output = json.loads(run.stdout)
            actual = output["generalDiagnostics"]
            assert Counter(map(key, actual)) == Counter(map(key, old["diagnostics"])), (project, name, sha)
            if old["diagnostics_match_cached_sweep"] is not None:
                assert old["diagnostics_match_cached_sweep"], (project, name, sha)
            result[project][name][sha] = {
                "command": old["command"], "cwd": old["cwd"], "exit": run.returncode,
                "summary": output["summary"], "diagnostics": actual,
                "matches_coordinator_complete_multiset": True,
                "coordinator_matches_cached_sweep": old["diagnostics_match_cached_sweep"],
            }
        if not ids:
            continue
        parent = {"pip": {"hidden_original": "a437ed124", "redirect_original": "e04be0312"},
                  "websockets": {"original": "361c8ffc3"},
                  "kornia": {"3.11:original": "361c8ffc3"}}[project][name]
        commit = {"pip": {"hidden_original": "b059e5b85", "redirect_original": "2e965020b"},
                  "websockets": {"original": "81d8253e1"},
                  "kornia": {"3.11:original": "81d8253e1"}}[project][name]
        before = result[project][name][parent]["diagnostics"]
        after = result[project][name][commit]["diagnostics"]
        removed = Counter(map(key, before)) - Counter(map(key, after))
        added = Counter(map(key, after)) - Counter(map(key, before))
        expected_removed, expected_added = Counter(), Counter()
        for identifier in ids:
            r = records[identifier]
            assert r["proj"] == project and r["attr"] == commit
            side = "old" if r["kind"] == "removed" else "new"
            candidates = before if side == "old" else after
            matched = [
                d for d in candidates if d["range"]["start"] == {"line": r["line"] - 1, "character": r["col"] - 1}
                and d["severity"] == r[side + "_sev"] and d.get("rule") == r[side + "_rule"]
                and d["message"].replace("\N{NO-BREAK SPACE}", " ") == r[side].replace("\N{NO-BREAK SPACE}", " ")
                and str(Path(d["file"]).resolve()).lower().endswith(r["file"].replace("/", "\\").lower())
            ]
            assert len(matched) == 1, (identifier, matched)
            (expected_removed if side == "old" else expected_added)[key(matched[0])] += 1
        assert removed == expected_removed and added == expected_added, (project, name, removed, added)
        result[project][name]["parent_commit_delta_exactly_selected_ids"] = sorted(ids)
        print(project, name, "exact selected-file delta", sorted(ids), flush=True)

git_parent = subprocess.check_output(
    ["git", "--no-pager", "rev-parse", "b059e5b85^"], encoding="utf-8"
).strip()
assert git_parent.startswith("e80c92027")
changed = subprocess.check_output(
    ["git", "--no-pager", "diff", "--name-only", "a437ed124", git_parent], encoding="utf-8"
).splitlines()
assert len(changed) == 2 and all(path.startswith("build/azuredevops/") and path.endswith(".yml") for path in changed), changed
result["pip"]["hidden_parent_comparison"] = {
    "actual_parent": git_parent, "source_equivalent_build": "a437ed124",
    "changed_files": changed, "exact_parent_build_was_not_replayed": True,
}
(here / "pip-websockets-kornia-independent-static.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Independently replayed every handoff selected file and control.")
