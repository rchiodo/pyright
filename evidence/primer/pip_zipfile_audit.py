import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 14)
assert (
    record["proj"], record["file"], record["line"], record["col"],
    record["kind"], record["attr"], record["new"],
) == ("pip", "src/pip/_vendor/distlib/compat.py", 273, 27, "removed", "3a024b2f4", None)
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"pip-zipfile-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    hits = [
        d for d in replay["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/src/pip/_vendor/distlib/compat.py")
        and d["range"]["start"] == {"line": 272, "character": 26}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    print(sha, "exact matches", count)


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 1 and not (commit - parent)
runtime = json.loads((root / "pip_zipfile_reduced.json").read_text(encoding="utf-8"))
assert runtime["id"] == 14 and runtime["line"] == 273 and runtime["instance_dict_type"] == "dict"
assert all(runtime[k] for k in ("zip_read_completed", "context_manager_closed", "invalid_base_rejected"))
assert not runtime["fallback_branch_active"]
print("Exact replays, selected-file delta, and extracted legacy-class witness verified.")
