import json
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    373: ("src/trio/_core/_tests/test_instrumentation.py", 209, 5, "reportUnknownVariableType"),
    374: ("src/trio/_core/_tests/test_instrumentation.py", 209, 15, "reportUnknownVariableType"),
    375: ("src/trio/_core/_tests/test_instrumentation.py", 209, 26, "reportUnknownVariableType"),
    376: ("src/trio/_core/_tests/test_instrumentation.py", 209, 43, "reportGeneralTypeIssues"),
    377: ("src/trio/_core/_tests/test_instrumentation.py", 211, 16, "reportUnknownArgumentType"),
    378: ("src/trio/_tests/test_highlevel_serve_listeners.py", 148, 27, "reportIndexIssue"),
    379: ("src/trio/_tests/test_highlevel_serve_listeners.py", 149, 16, "reportIndexIssue"),
}
assert len(records) == 3560
for sha, count in (("a28cce407", 0), ("d4b91d37b", 0), ("824f8ab0b", 1), ("2981f9f1c", 1)):
    diagnostics = json.loads((root / f"trio-logging-{sha}.json").read_text(encoding="utf-8-sig"))
    for record_id, (file, line, col, rule) in expected.items():
        record = records[record_id]
        assert record["proj"] == "trio" and record["file"] == file
        assert record["attr"] == "824f8ab0b" and record["kind"] == "added"
        assert (record["line"], record["col"]) == (line, col) and record["old"] is None
        matching = [
            d for d in diagnostics["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/" + file)
            and d["range"]["start"] == {"line": line - 1, "character": col - 1}
            and d.get("rule") == rule and d["message"] == record["new"]
        ]
        assert len(matching) == count
        print(sha, record_id, line, col, len(matching))

for sha, count in (("d4b91d37b", 0), ("824f8ab0b", 7), ("2981f9f1c", 7)):
    probe = json.loads((root / f"trio-logging-probe-{sha}.json").read_text(encoding="utf-8-sig"))
    assert probe["summary"]["errorCount"] == count and probe["summary"]["warningCount"] == 0
    assert all(d["range"]["start"]["line"] + 1 <= 14 for d in probe["generalDiagnostics"])
    if count:
        assert sorted(d["rule"] for d in probe["generalDiagnostics"]) == sorted(rule for _, _, _, rule in expected.values())

for analyzer in ("d4b91d37b", "824f8ab0b"):
    for stubs in ("d4b91d37b", "824f8ab0b"):
        cross = json.loads((root / f"trio-logging-cross-{analyzer}-{stubs}.json").read_text(encoding="utf-8-sig"))
        same_stubs = json.loads((root / f"trio-logging-probe-{stubs}.json").read_text(encoding="utf-8-sig"))
        signature = lambda diag: (diag["range"], diag["severity"], diag.get("rule"), diag["message"])
        assert [signature(d) for d in cross["generalDiagnostics"]] == [
            signature(d) for d in same_stubs["generalDiagnostics"]
        ]

text = (root / "trio_logging_runtime.txt").read_text(encoding="utf-8-sig")
evidence = json.loads(next(line.removeprefix("RUNTIME_EVIDENCE ") for line in text.splitlines()
                           if line.startswith("RUNTIME_EVIDENCE ")))
assert evidence["pytest_exit"] == 0 and len(evidence["outcomes"]) == 2
assert all(outcome["outcome"] == "passed" for outcome in evidence["outcomes"])
assert len(evidence["observations"]) == 11 and all(o["is_tuple"] for o in evidence["observations"])
assert evidence["explicit_false_logrecord"]
assert {f["operation"] for f in evidence["false_failures"]} == {"unpack", "index"}
print("Exact replays, strict guard probe, original-test observations, and False control verified.")
