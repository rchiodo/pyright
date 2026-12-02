import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 802)
assert (record["proj"], record["file"], record["line"], record["col"], record["kind"], record["attr"], record["new"]) == (
    "comtypes", "comtypes/_post_coinit/unknwn.py", 408, 13, "removed", "3a024b2f4", None
)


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
    replay = json.loads((root / f"comtypes-query-interface-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    diagnostics = replay["generalDiagnostics"]
    hits = [
        d for d in diagnostics
        if d["file"].lower().endswith(r"comtypes\_post_coinit\unknwn.py")
        and d["range"]["start"] == {"line": 407, "character": 12}
        and d.get("rule") == "reportIndexIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    replays[sha] = Counter(map(signature, diagnostics))
    print(sha, "target matches", len(hits))

assert sum((replays["3e6e26db5"] - replays["3a024b2f4"]).values()) == 1
assert not (replays["3a024b2f4"] - replays["3e6e26db5"])
runtime = json.loads((root / "comtypes_query_interface_runtime.json").read_text(encoding="utf-8"))
assert runtime["id"] == 802 and runtime["original_test_passed"]
assert runtime["original_test_line_hits"] == 0 and runtime["synthetic_metadata_line_hits"] == 1
assert runtime["events"] == [{"pointer_type": "POINTER(IUnknown)", "dictionary_type": "dict"}]
assert runtime["marker_preserved_by_identity"] and runtime["no_marker_control_skipped_assignment"]
print("Exact removal, selected-file delta and actual COM pointer witness verified.")
