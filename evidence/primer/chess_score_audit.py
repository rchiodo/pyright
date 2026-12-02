import json
from pathlib import Path

root = Path(__file__).parent
records = json.loads((root / "verification.json").read_text(encoding="utf-8"))
records = {record["id"]: record for record in records}
expected_lines = {1: 518, 2: 524, 3: 530, 4: 536}
assert len(records) == 3560
for sha, count in (("a28cce407", 0), ("e55d93481", 0), ("e6d4bda98", 1), ("2981f9f1c", 1)):
    diagnostics = json.loads((root / f"chess-score-{sha}.json").read_text(encoding="utf-8-sig"))
    for record_id, line in expected_lines.items():
        record = records[record_id]
        assert record["proj"] == "python-chess" and record["file"] == "chess/engine.py"
        assert record["attr"] == "e6d4bda98" and record["kind"] == "added"
        assert record["line"] == line and record["col"] == 20 and record["old"] is None
        matching = [
            d for d in diagnostics["generalDiagnostics"]
            if d["file"].lower().endswith(r"\chess\engine.py")
            and d["range"]["start"] == {"line": line - 1, "character": 19}
            and d.get("rule") == "reportOperatorIssue"
        ]
        assert len(matching) == count
        if matching:
            assert matching[0]["severity"] == "error" and matching[0]["message"] == record["new"]
        print(sha, record_id, line, len(matching))
probe = json.loads((root / "chess-score-probe-main.json").read_text(encoding="utf-8-sig"))
assert probe["summary"]["filesAnalyzed"] == 1
assert probe["summary"]["errorCount"] == probe["summary"]["warningCount"] == 0
runtime = (root / "chess_score_runtime.txt").read_text(encoding="utf-8-sig")
assert "196 successful ordered comparisons" in runtime
assert all(f"{op}: TypeError:" in runtime for op in ("lt", "le", "gt", "ge"))
print("Exact record replays, zero-diagnostic custom subclass, and runtime witnesses verified.")
