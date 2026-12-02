import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 801)
assert (
    record["proj"], record["file"], record["line"], record["col"],
    record["kind"], record["attr"], record["new"],
) == ("cloud-init", "tests/unittests/test_persistence.py", 66, 9, "removed", "3a024b2f4", None)
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"cloud-init-pickle-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    hits = [
        d for d in replay["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/tests/unittests/test_persistence.py")
        and d["range"]["start"] == {"line": 65, "character": 8}
        and d.get("rule") == "reportIncompatibleMethodOverride" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    print(sha, "exact matches", count)


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 1 and not (commit - parent)
runtime = json.loads((root / "cloud_init_pickle_runtime.json").read_text(encoding="utf-8"))
assert runtime["selector"].endswith("::test_subclasses[MissingVersionHandled]")
assert runtime["reports"] == [{"when": phase, "outcome": "passed"} for phase in ("setup", "call", "teardown")]
assert runtime["events"] == [{"operation": "getstate", "returned_actual_instance_dict": True},
                             {"operation": "unpickle", "version": 0}]
print("Exact replays, selected-file delta, and original pickle test verified.")
