import hashlib
import json
from collections import Counter
from pathlib import Path

local = Path(__file__).parent
evidence = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
primer = {r["id"]: r for r in json.loads((local / "verification.json").read_text(encoding="utf-8"))}
verified = json.loads((evidence / "sklearn-version-order-verified.json").read_text(encoding="utf-8"))
runtime = json.loads((evidence / verified["runtime_file"]).read_text(encoding="utf-8"))
expected = {739: 104, 740: 110, 741: 122, 742: 128}
assert [r["id"] for r in verified["primer_records"]] == list(expected)
for record in verified["primer_records"]:
    live = primer[record["id"]]
    assert {k: v for k, v in live.items() if k not in ("category", "reason")} == {
        k: v for k, v in record.items() if k not in ("category", "reason")
    }
    assert (live["proj"], live["file"], live["line"], live["col"], live["attr"], live["kind"], live["old"]) == (
        "scikit-learn", "sklearn/externals/_packaging/version.py",
        expected[record["id"]], 16, "e6d4bda98", "added", None
    )
for path_key, hash_key in (("source", "source_sha256"), ("structures", "structures_sha256"),
                           ("probe", "probe_sha256")):
    assert hashlib.sha256(Path(runtime[path_key]).read_bytes()).hexdigest() == runtime[hash_key]
assert runtime["concrete_versions"] == {"pep": 10, "legacy": 4, "comparisons": 784}
assert [(x["operator"], x["line"]) for x in runtime["mismatched_subclass"]] == [
    ("lt", 104), ("le", 110), ("ge", 122), ("gt", 128)
]
assert all("TypeError" in x["error"] and "'int' and 'str'" in x["error"]
           for x in runtime["mismatched_subclass"])
source_path = runtime["source"].casefold()
probe_path = runtime["probe"].casefold()
replays = {}
for sha, count in (("a28cce407", 0), ("e55d93481", 0), ("e6d4bda98", 1), ("2981f9f1c", 1)):
    report = json.loads((evidence / f"sklearn-version-order-replay-{sha}.json").read_text(encoding="utf-8"))
    assert report["result"]["summary"]["filesAnalyzed"] == 2
    diags = report["result"]["generalDiagnostics"]
    assert not [d for d in diags if d["file"].casefold() == probe_path]
    replays[sha] = [d for d in diags if d["file"].casefold() == source_path]
    for record_id, line in expected.items():
        hits = [d for d in replays[sha] if d["range"]["start"] == {"line": line - 1, "character": 15}
                and d["severity"] == "error" and d.get("rule") == "reportOperatorIssue"
                and d["message"] == primer[record_id]["new"]]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "all four matches", count, "each; probe diagnostics 0")


def signature(d):
    return (d["file"].casefold(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["e55d93481"]))
commit = Counter(map(signature, replays["e6d4bda98"]))
assert not (parent - commit) and sum((commit - parent).values()) == 4
print("Exact primer identities, evidence hashes, static probe, selected-file delta and runtime data verified.")
