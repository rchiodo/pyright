import hashlib
import json
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
ids = {1246, 1569, 1575, 1576, 1591, 2806, 2807, 2855}
records = {r["id"]: r for r in json.loads((HERE / "attributed.json").read_bytes()) if r["id"] in ids}
assert set(records) == ids

old_common = "tuple[Unknown, ...] | Unknown | Product | Basic | Expr | One"
new_common = "tuple[Unknown, ...] | Expr | Product | Basic | One | Unknown"
replacements = {
    **{i: (old_common, new_common) for i in (1569, 1575, 1576, 1591, 2806)},
    2807: (
        "Probability | tuple[Unknown, ...] | Sum | Expr | ZeroMatrix",
        "Probability | tuple[Unknown, ...] | Expr | Sum | ZeroMatrix",
    ),
    2855: (
        "tuple[Unknown, ...] | ArraySum | Expr | ZeroMatrix",
        "tuple[Unknown, ...] | Expr | ArraySum | ZeroMatrix",
    ),
}
for identifier, (old, new) in replacements.items():
    record = records[identifier]
    assert old in record["old"]
    assert Counter(old.split(" | ")) == Counter(new.split(" | "))
    assert record["old"].replace(old, new) == record["new"]
old, new = records[1246]["old"].splitlines(), records[1246]["new"].splitlines()
assert old[:2] == new[:2] and Counter(old[2:]) == Counter(new[2:]) and old[2:] != new[2:]


def snapshot(path, expected, group, file_count):
    data = json.loads(path.read_bytes())
    assert data["summary"]["filesAnalyzed"] == file_count
    result = {}
    for identifier in group:
        record = records[identifier]
        hits = [
            d for d in data["generalDiagnostics"]
            if d["file"].replace("\\", "/").casefold().endswith(record["file"].casefold())
            and d["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
            and d["message"] == record[expected]
        ]
        assert len(hits) == 1, (identifier, path, len(hits))
        diagnostic = hits[0]
        assert diagnostic["severity"] == record[f"{expected}_sev"]
        assert diagnostic["rule"] == record[f"{expected}_rule"]
        result[str(identifier)] = {
            "range": diagnostic["range"], "rule": diagnostic["rule"], "severity": diagnostic["severity"],
        }
    return {
        "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "files_analyzed": file_count, "matches": result,
    }


sympy_ids = ids - {1246}
full_parent = HERE / "sympy-order-full-e4967c79c.json"
sympy = {
    "release": snapshot(ROOT / r"full\a28cce407\sympy.json", "old", sympy_ids, 1568),
    "exact_parent": snapshot(full_parent, "old", sympy_ids, 1568),
    "change": snapshot(ROOT / r"full\a07bbdeae\sympy.json", "new", sympy_ids, 1568),
    "main": snapshot(ROOT / r"full\2981f9f1c\sympy.json", "new", sympy_ids, 1568),
}
mongo = {
    "release": snapshot(ROOT / r"sweep\a28cce407\mongo-python-driver.json", "old", {1246}, 4),
    "exact_parent": snapshot(ROOT / r"sweep\d4b91d37b\mongo-python-driver.json", "old", {1246}, 4),
    "change": snapshot(ROOT / r"sweep\824f8ab0b\mongo-python-driver.json", "new", {1246}, 4),
    "main": snapshot(ROOT / r"sweep\2981f9f1c\mongo-python-driver.json", "new", {1246}, 4),
}
for group in (sympy, mongo):
    assert all(value["matches"] == group["release"]["matches"] for value in group.values())
parent_replay = json.loads((HERE / "sympy-order-full-parent-replay.json").read_bytes())
assert parent_replay["sha256"] == sympy["exact_parent"]["sha256"]
assert all(target["state"] == "old" for target in parent_replay["targets"].values())

result = {
    "ids": sorted(ids),
    "message_transforms_exact": True,
    "sympy_full_project_parent_commit": ["e4967c79c", "a07bbdeae"],
    "mongo_selected_files_parent_commit": ["d4b91d37b", "824f8ab0b"],
    "sympy": sympy,
    "mongo": mongo,
    "sympy_parent_replay": str(HERE / "sympy-order-full-parent-replay.json"),
    "limits": [
        "ORDER-DEP remains the original sweep attribution label; differing selected-file messages do not prove order dependence.",
        "The full SymPy parent/commit transition is observed for these seven exact records in this 1568-file invocation.",
        "Mongo evidence is a four-file sweep, not a full-project replay or a judgment on its retained warning.",
    ],
}
(HERE / "union-order-remaining-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Verified exact order-only transformations and parent/commit snapshots for", sorted(ids))
