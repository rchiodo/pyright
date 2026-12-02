import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {61: (691, 41, "reportArgumentType"), 62: (819, 16, "reportReturnType"),
            63: (822, 23, "reportAttributeAccessIssue")}
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"ignite-metric-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    for record_id, (line, col, rule) in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("ignite", "ignite/metrics/metric.py", line, col, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/ignite/metrics/metric.py")
            and d["range"]["start"] == {"line": line - 1, "character": col - 1}
            and d.get("rule") == rule and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "all three matches", count, "each")


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 3 and not (commit - parent)
runtime = json.loads((root / "ignite_metric_reduced.json").read_text(encoding="utf-8"))
assert runtime["ids"] == [61, 62, 63] and runtime["lines"] == [691, 819, 822]
assert runtime["instance_dict_type"] == "dict"
assert all(runtime[k] for k in ("getstate_returns_same_dict", "numeric_load_updates_instance",
                                "setstate_updates_instance", "missing_key_rejected"))
print("Exact replays, selected-file delta, and reduced numeric-state witness verified.")
