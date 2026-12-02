import hashlib
import json
from collections import Counter
from pathlib import Path

local = Path(__file__).parent
evidence = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
primer = {r["id"]: r for r in json.loads((local / "verification.json").read_text(encoding="utf-8"))}
verified = json.loads((evidence / "sklearn-clip-iinfo-verified.json").read_text(encoding="utf-8"))
runtime = json.loads((evidence / verified["runtime_file"]).read_text(encoding="utf-8"))
expected = {493: (172, 23), 494: (172, 32), 495: (172, 46), 496: (172, 55),
            497: (183, 23), 498: (183, 32), 499: (183, 46), 500: (183, 55)}
assert [r["id"] for r in verified["primer_records"]] == list(expected)
for record in verified["primer_records"]:
    live = primer[record["id"]]
    assert {k: v for k, v in live.items() if k not in ("category", "reason", "attribution")} == {
        k: v for k, v in record.items() if k not in ("category", "reason", "attribution")
    }
    assert (live["proj"], live["file"], live["line"], live["col"], live["attr"], live["kind"], live["new"]) == (
        "scikit-learn", "sklearn/externals/array_api_compat/numpy/_aliases.py",
        *expected[record["id"]], "d95fe63b7", "removed", None
    )
assert hashlib.sha256(Path(runtime["source"]).read_bytes()).hexdigest() == runtime["source_sha256"]
assert hashlib.sha256((evidence / "sklearn_clip_iinfo_type_probe.py").read_bytes()).hexdigest() == verified["type_probe_sha256"]
assert runtime["numpy_version"] == "2.4.6"
assert [c["dtype"] for c in runtime["integer_cases"]] == ["int8", "int16", "int32", "uint8"]
for case in runtime["integer_cases"]:
    assert case["result"] == [0, 5, 10] and len(case["iinfo_calls"]) == 4
    assert {(c["line"], c["start_column"]) for c in case["iinfo_calls"]} == {
        (172, 23), (172, 46), (183, 23), (183, 46)
    }
    assert all(c["dtype"] == case["dtype"] for c in case["iinfo_calls"])
assert runtime["floating_control"] == {"dtype": "float32", "result": [0.0, 5.0, 10.0], "iinfo_calls": []}
for control, line in zip(runtime["timedelta_controls"], (172, 183), strict=True):
    assert control["dtype"] == "timedelta64[D]" and "Invalid integer data type" in control["error"]
    assert [(c["line"], c["start_column"]) for c in control["iinfo_calls"]] == [(line, 46)]
replays = {}
for sha, count in (("a28cce407", 1), ("6ecfcaf52", 1), ("d95fe63b7", 0), ("2981f9f1c", 0)):
    report = json.loads((evidence / f"sklearn-clip-iinfo-replay-{sha}.json").read_text(encoding="utf-8"))
    assert report["result"]["summary"]["filesAnalyzed"] == 1
    replays[sha] = [d for d in report["result"]["generalDiagnostics"]
                    if d["file"].casefold() == runtime["source"].casefold()]
    for record_id, (line, col) in expected.items():
        rule = "reportCallIssue" if record_id % 2 else "reportArgumentType"
        hits = [d for d in replays[sha] if d["range"]["start"] == {"line": line - 1, "character": col - 1}
                and d["severity"] == "error" and d.get("rule") == rule
                and d["message"] == primer[record_id]["old"]]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "all eight matches", count, "each")


def signature(d):
    return (d["file"].casefold(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


before = Counter(map(signature, replays["6ecfcaf52"]))
after = Counter(map(signature, replays["d95fe63b7"]))
assert sum((before - after).values()) == 8 and not (after - before)
for sha in ("a28cce407", "2981f9f1c"):
    report = json.loads((evidence / f"sklearn-clip-iinfo-type-replay-{sha}.json").read_text(encoding="utf-8"))
    diags = report["result"]["generalDiagnostics"]
    assert len(diags) == 3 and all(d["severity"] == "error" for d in diags)
    assert [d["range"]["start"]["line"] + 1 for d in diags] == [11, 11, 14]
    assert all("list[int]" in d["message"] for d in diags[:2]) and "timedelta64" in diags[2]["message"]
print("Exact identities, evidence hashes, bounded snapshot delta and selected runtime/type controls verified.")
