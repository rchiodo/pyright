import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    360: ("jax/experimental/sparse/bcoo.py", 2728),
    361: ("jax/experimental/sparse/bcsr.py", 915),
    362: ("jax/experimental/sparse/csr.py", 145),
    363: ("jax/experimental/sparse/csr.py", 220),
}
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"jax-sparse-dict-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 3
    replays[sha] = replay
    for record_id, (file, line) in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("jax", file, line, 18, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/" + file)
            and d["range"]["start"] == {"line": line - 1, "character": 17}
            and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "all four", count, "matches each")


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 4 and not (commit - parent)
runtime = json.loads((root / "jax_sparse_dict_reduced.json").read_text(encoding="utf-8"))
observations = {o["id"]: o for o in runtime["observations"]}
assert observations.keys() == expected.keys()
assert all(o["instance_dict_type"] == "dict" and o["valid_update_completed"] and o["invalid_keys_rejected"]
           for o in observations.values())
print("Exact replays, selected-file delta, and reduced source witnesses verified.")
