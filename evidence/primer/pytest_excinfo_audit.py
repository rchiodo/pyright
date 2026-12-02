import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
record = records[59]
assert (
    record["proj"], record["file"], record["line"], record["col"],
    record["kind"], record["attr"], record["new"],
) == ("pytest", "src/_pytest/unittest.py", 296, 23, "removed", "3a024b2f4", None)
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"pytest-excinfo-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    replays[sha] = replay
    hits = [
        d for d in replay["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/src/_pytest/unittest.py")
        and d["range"]["start"] == {"line": 295, "character": 22}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    print(sha, len(hits))


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 1 and not (commit - parent)
runtime = json.loads((root / "pytest_excinfo_runtime.json").read_text(encoding="utf-8"))
assert runtime["pytest_exit"] == 0
assert len(runtime["outcomes"]) == 3 and all(o["outcome"] == "passed" for o in runtime["outcomes"])
assert len(runtime["events"]) == 1 and runtime["events"][0] == {
    "type": "TestCaseFunction", "before_len": 0, "appended": True, "after_len": 1,
}
print("Exact replays, selected-file delta, and original unittest test witness verified.")
