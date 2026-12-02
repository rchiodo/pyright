import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
record = next(r for r in json.loads((root / "verification.json").read_text(encoding="utf-8")) if r["id"] == 1237)
assert (record["proj"], record["file"], record["line"], record["col"], record["kind"], record["attr"], record["new"]) == (
    "ibis", "ibis/expr/types/structs.py", 225, 14, "removed", "3a024b2f4", None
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
    replay = json.loads((root / f"ibis-struct-state-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 1
    diagnostics = replay["generalDiagnostics"]
    hits = [
        d for d in diagnostics
        if d["file"].lower().endswith(r"ibis\expr\types\structs.py")
        and d["range"]["start"] == {"line": 224, "character": 13}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    replays[sha] = Counter(map(signature, diagnostics))
    print(sha, "target matches", len(hits))

removed = replays["3e6e26db5"] - replays["3a024b2f4"]
added = replays["3a024b2f4"] - replays["3e6e26db5"]
assert sum(removed.values()) == 1 and not added
runtime = json.loads((root / "ibis_struct_state_runtime.json").read_text(encoding="utf-8"))
assert runtime["id"] == 1237
assert [(v["class"], v["has_instance_dict"]) for v in runtime["results"]] == [
    ("StructScalar", False), ("StructColumn", True)
]
assert all("immutable" in v["direct_setstate_error"] and v["pickle_same_class_and_op"]
           and v["pickle_setstate_calls"] == 0 for v in runtime["results"])
print("Selected-file delta and two actual-class runtime witnesses verified; verdict remains undetermined.")
