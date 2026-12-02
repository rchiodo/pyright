import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 905)
assert (
    record["proj"], record["file"], record["line"], record["col"],
    record["kind"], record["attr"], record["new"],
) == ("prefect", "src/prefect/task_runners.py", 562, 23, "removed", "3a024b2f4", None)
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"prefect-task-runner-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    hits = [
        d for d in replay["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/src/prefect/task_runners.py")
        and d["range"]["start"] == {"line": 561, "character": 22}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    print(sha, "exact matches", count)


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 1 and not (commit - parent)
runtime = json.loads((root / "prefect_task_runner_reduced.json").read_text(encoding="utf-8"))
assert runtime["id"] == 905 and runtime["line"] == 562 and runtime["instance_dict_type"] == "dict"
assert all(runtime[k] for k in ("pickle_roundtrip_completed", "lock_recreated", "invalid_state_rejected"))
print("Exact replays, selected-file delta, and reduced pickle witness verified.")
