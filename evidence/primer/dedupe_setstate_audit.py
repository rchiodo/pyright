import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 94)
assert (
    record["proj"], record["file"], record["line"], record["col"],
    record["kind"], record["attr"], record["new"],
) == ("dedupe", "dedupe/predicates.py", 146, 23, "removed", "3a024b2f4", None)
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"dedupe-setstate-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    hits = [
        d for d in replay["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/dedupe/predicates.py")
        and d["range"]["start"] == {"line": 145, "character": 22}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    print(sha, "exact matches", count)


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 1 and not (commit - parent)
runtime = json.loads((root / "dedupe_setstate_reduced.json").read_text(encoding="utf-8"))
assert runtime["id"] == 94 and runtime["line"] == 146
assert runtime["instance_dict_type"] == "dict" and runtime["class_dict_type"] == "mappingproxy"
assert runtime["update_completed"] and runtime["missing_index_control"]
print("Exact replays, selected-file delta, and reduced source witness verified.")
