import json
from pathlib import Path

root = Path(__file__).parent
records = json.loads((root / "verification.json").read_text(encoding="utf-8"))
records = {record["id"]: record for record in records}
expected_lines = {21: 2941, 22: 2944, 23: 2947, 24: 2950}
assert len(records) == 3560
for sha, count in (("a28cce407", 0), ("e55d93481", 0), ("e6d4bda98", 1), ("2981f9f1c", 1)):
    diagnostics = json.loads((root / f"pip-distribution-{sha}.json").read_text(encoding="utf-8-sig"))
    for record_id, line in expected_lines.items():
        record = records[record_id]
        assert record["proj"] == "pip" and record["file"] == "src/pip/_vendor/pkg_resources/__init__.py"
        assert record["attr"] == "e6d4bda98" and record["kind"] == "added"
        assert record["line"] == line and record["col"] == 16 and record["old"] is None
        matching = [
            d for d in diagnostics["generalDiagnostics"]
            if d["file"].lower().endswith(r"\pip\_vendor\pkg_resources\__init__.py")
            and d["range"]["start"] == {"line": line - 1, "character": 15}
            and d.get("rule") == "reportOperatorIssue"
        ]
        assert len(matching) == count
        if matching:
            assert matching[0]["severity"] == "error" and matching[0]["message"] == record["new"]
        print(sha, record_id, line, len(matching))
probe = json.loads((root / "pip-distribution-probe-main.json").read_text(encoding="utf-8-sig"))
assert probe["summary"]["filesAnalyzed"] == 1
assert probe["summary"]["errorCount"] == probe["summary"]["warningCount"] == 0
runtime = (root / "pip_distribution_runtime.txt").read_text(encoding="utf-8-sig")
assert all(f"{op}: TypeError:" in runtime for op in ("lt", "le", "gt", "ge"))
assert "all four control comparisons completed" in runtime
print("Exact record replays, zero-diagnostic witness, and runtime comparisons verified.")
