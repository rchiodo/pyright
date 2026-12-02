import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    3426: ("pytensor/graph/basic.py", 276, 13, "reportIndexIssue"),
    3427: ("pytensor/graph/fg.py", 912, 13, "reportIndexIssue"),
    3430: ("pytensor/link/c/op.py", 162, 23, "reportAttributeAccessIssue"),
    3431: ("pytensor/link/c/params_type.py", 433, 23, "reportAttributeAccessIssue"),
    3432: ("pytensor/link/c/type.py", 278, 23, "reportAttributeAccessIssue"),
    3433: ("pytensor/link/vm.py", 1322, 23, "reportAttributeAccessIssue"),
    3434: ("pytensor/printing.py", 1727, 23, "reportAttributeAccessIssue"),
    3435: ("pytensor/scalar/basic.py", 4170, 23, "reportAttributeAccessIssue"),
    3439: ("pytensor/scan/op.py", 1059, 23, "reportAttributeAccessIssue"),
    3440: ("pytensor/scan/op.py", 1064, 23, "reportAttributeAccessIssue"),
    3445: ("pytensor/tensor/blas/gemm.py", 124, 23, "reportAttributeAccessIssue"),
    3446: ("pytensor/tensor/elemwise.py", 183, 23, "reportAttributeAccessIssue"),
    3447: ("pytensor/tensor/elemwise.py", 446, 27, "reportArgumentType"),
    3448: ("pytensor/tensor/elemwise.py", 464, 11, "reportAttributeAccessIssue"),
    3449: ("pytensor/tensor/elemwise.py", 465, 11, "reportAttributeAccessIssue"),
    3450: ("pytensor/tensor/elemwise.py", 466, 11, "reportAttributeAccessIssue"),
}
assert len(records) == 3560
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"pytensor-instance-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 11
    replays[sha] = replay
    for record_id, (file, line, col, rule) in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("pytensor", file, line, col, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/" + file)
            and d["range"]["start"] == {"line": line - 1, "character": col - 1}
            and d.get("rule") == rule
            and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "all 16", count, "matches each")


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 16 and not (commit - parent)
assert Counter(s[3] for s in (parent - commit).elements()) == {
    "reportAttributeAccessIssue": 13, "reportIndexIssue": 2, "reportArgumentType": 1,
}
runtime = json.loads((root / "pytensor_instance_runtime.json").read_text(encoding="utf-8"))
observations = {o["id"]: o for o in runtime["observations"]}
assert observations.keys() == expected.keys()
assert all(observations[i]["update_completed"] and observations[i]["instance_dict_type"] == "dict"
           for i in (3430, 3431, 3432, 3433, 3434, 3435, 3439, 3445, 3446))
assert observations[3440]["pop_completed"]
assert all(observations[i]["events"] >= 1 for i in (3426, 3427, 3447, 3448, 3449, 3450))
assert observations[3447]["setstate_received_same_instance_dict"]
print("Exact replays, complete selected-file delta, and all 16 bounded witnesses verified.")
