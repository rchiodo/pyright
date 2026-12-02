import json
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    228: ("optuna/samplers/_ga/_base.py", 69),
    229: ("optuna/storages/_cached_storage.py", 74),
    230: ("optuna/storages/_grpc/client.py", 110),
    231: ("optuna/storages/_in_memory.py", 66),
    232: ("optuna/storages/_rdb/storage.py", 277),
    233: ("optuna/storages/journal/_redis.py", 53),
    234: ("optuna/storages/journal/_storage.py", 124),
}
assert len(records) == 3560
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"optuna-setstate-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 7
    for record_id, (file, line) in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("optuna", file, line, 23, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/" + file)
            and d["range"]["start"] == {"line": line - 1, "character": 22}
            and d.get("rule") == "reportAttributeAccessIssue"
            and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    assert replay["summary"]["errorCount"] == 7 * count
    print(sha, "all seven", count, "matches each")

runtime = json.loads((root / "optuna_setstate_runtime.json").read_text(encoding="utf-8"))
observations = {o["id"]: o for o in runtime["observations"]}
assert observations.keys() == expected.keys()
for record_id, (file, line) in expected.items():
    o = observations[record_id]
    assert o["line"] == line
    assert o["instance_dict_type"] == "dict" and o["class_dict_type"] == "mappingproxy"
    assert o["original_update_completed"] and o["later_setup_skipped"]
assert observations[228]["synthetic_concrete_subclass"]
assert not any(observations[i]["synthetic_concrete_subclass"] for i in range(229, 235))
print("Exact replays and seven original update calls verified; no complete state restorations claimed.")
