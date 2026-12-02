import json
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    99: ("scrapy", "tests/test_crawl.py", 241, 16),
    100: ("scrapy", "tests/test_crawl.py", 254, 16),
    101: ("scrapy", "tests/test_pipeline_files.py", 491, 16),
    3479: ("zulip", "zerver/tests/test_email_mirror.py", 2264, 34),
}
MESSAGE = '"__getitem__" method not defined on type "Literal[False]"'
assert len(records) == 3560

def load(name):
    return json.loads((root / name).read_text(encoding="utf-8-sig"))

def count(diags, file, line, col, record):
    return sum(
        1 for d in diags["generalDiagnostics"]
        if d["file"].lower().replace("\\", "/").endswith("/" + file.lower())
        and d["range"]["start"] == {"line": line - 1, "character": col - 1}
        and d["message"] == record["new"] and d.get("rule") == "reportIndexIssue"
    )

runs = [(s, s, s) for s in ("a28cce407", "d4b91d37b", "824f8ab0b", "2981f9f1c")]
runs += [("cross-d4b91d37b-824f8ab0b", "d4b91d37b", "824f8ab0b"), ("cross-824f8ab0b-d4b91d37b", "824f8ab0b", "d4b91d37b")]
for record_id, (proj, file, line, col) in expected.items():
    r = records[record_id]
    assert (r["proj"], r["file"], r["line"], r["col"], r["kind"], r["old"], r["new"], r["attr"]) == (
        proj, file, line, col, "added", None, MESSAGE, "824f8ab0b"), r
    for suffix, analyzer, stubs in runs:
        n = count(load(f"logging-exc-{proj}-{suffix}.json"), file, line, col, r)
        assert n == (1 if stubs == "824f8ab0b" or stubs == "2981f9f1c" else 0), (record_id, suffix, n)
        print(record_id, suffix, n)

for proj, delta in (("scrapy", 3), ("zulip", 1)):
    base = load(f"logging-exc-{proj}-d4b91d37b.json")["generalDiagnostics"]
    new = load(f"logging-exc-{proj}-824f8ab0b.json")["generalDiagnostics"]
    sig = lambda d: (d["file"], json.dumps(d["range"]), d.get("rule"), d["message"])
    added = [d for d in new if sig(d) not in set(map(sig, base))]
    removed = [d for d in base if sig(d) not in set(map(sig, new))]
    assert len(added) == delta and not removed and all(d["message"] == MESSAGE for d in added), (proj, added, removed)
    assert load(f"logging-exc-{proj}-a28cce407.json")["summary"]["errorCount"] == load(f"logging-exc-{proj}-d4b91d37b.json")["summary"]["errorCount"]

text = (root / "scrapy_logging_runtime.txt").read_text(encoding="utf-8-sig")
ev = json.loads(next(l.removeprefix("RUNTIME_EVIDENCE ") for l in text.splitlines() if l.startswith("RUNTIME_EVIDENCE ")))
assert ev["pytest_exit"] == 0 and len(ev["outcomes"]) == 3 and all(o["outcome"] == "passed" for o in ev["outcomes"])
assert ev["observations"] and all(o["is_tuple"] for o in ev["observations"])
trio = (root / "trio_logging_runtime.txt").read_text(encoding="utf-8-sig")
assert '"explicit_false_logrecord": true' in trio
print("Exact replays, cross-swaps, file deltas, scrapy original tests, and reused False control verified.")
