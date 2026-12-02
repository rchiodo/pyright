import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {243: 279, 244: 280}
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"poetry-setpaths-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    for record_id, line in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("poetry", "src/poetry/utils/env/base_env.py", line, 23, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/src/poetry/utils/env/base_env.py")
            and d["range"]["start"] == {"line": line - 1, "character": 22}
            and d.get("rule") == "reportAttributeAccessIssue"
            and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "both matches", count, "each")


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 2 and not (commit - parent)
runtime = json.loads((root / "poetry_setpaths_runtime.json").read_text(encoding="utf-8"))
assert [e["line"] for e in runtime["events"]] == [279, 280]
assert all(e["instance_dict_type"] == "dict" for e in runtime["events"])
assert all(runtime[k] for k in ("paths_updated", "both_cached_keys_removed", "missing_keys_control_passed"))
print("Exact replays, selected-file delta, and both cache invalidation witnesses verified.")
