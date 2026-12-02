import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
targets = {
    1151: ("tests/debugging/mocking.py", 191, 39),
    1152: ("tests/debugging/mocking.py", 193, 35),
    1153: ("tests/debugging/mocking.py", 205, 32),
    1154: ("tests/debugging/mocking.py", 207, 30),
    1155: ("tests/debugging/test_config.py", 34, 70),
    1156: ("tests/debugging/test_config.py", 39, 70),
    1159: ("tests/testing/mocks.py", 63, 30),
    1160: ("tests/utils.py", 141, 22),
}


def signature(diagnostic):
    return (
        diagnostic["file"].lower(),
        json.dumps(diagnostic["range"], sort_keys=True),
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"],
    )


replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"ddtrace-config-dict-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 4
    diagnostics = replay["generalDiagnostics"]
    for record_id, (file, line, col) in targets.items():
        record = records[record_id]
        assert (record["proj"], record["file"], record["line"], record["col"],
                record["kind"], record["attr"], record["new"]) == (
                    "dd-trace-py", file, line, col, "removed", "3a024b2f4", None)
        hits = [
            d for d in diagnostics
            if d["file"].lower().replace("\\", "/").endswith(file)
            and d["range"]["start"] == {"line": line - 1, "character": col - 1}
            and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    replays[sha] = Counter(map(signature, diagnostics))
    print(sha, "all target matches", count)

assert sum((replays["3e6e26db5"] - replays["3a024b2f4"]).values()) == 8
assert not (replays["3a024b2f4"] - replays["3e6e26db5"])
runtime = json.loads((root / "ddtrace_config_dict_reduced.json").read_text(encoding="utf-8"))
assert set(runtime["ids"]) == set(targets)
assert {(event["file"], event["line"]) for event in runtime["events"]} == {
    (Path(file).name, line) for file, line, _ in targets.values()
}
print("Eight exact removals and source-extracted configuration witnesses verified.")
