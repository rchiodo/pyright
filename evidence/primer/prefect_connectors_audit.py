import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
targets = {
    853: ("src/integrations/prefect-gcp/prefect_gcp/bigquery.py", 1681),
    861: ("src/integrations/prefect-snowflake/prefect_snowflake/database.py", 827),
    862: ("src/integrations/prefect-sqlalchemy/prefect_sqlalchemy/database.py", 657),
    863: ("src/integrations/prefect-sqlalchemy/prefect_sqlalchemy/database.py", 1325),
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
    replay = json.loads((root / f"prefect-connectors-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 3
    diagnostics = replay["generalDiagnostics"]
    for record_id, (file, line) in targets.items():
        record = records[record_id]
        assert (record["proj"], record["file"], record["line"], record["col"],
                record["kind"], record["attr"], record["new"]) == (
                    "prefect", file, line, 23, "removed", "3a024b2f4", None)
        hits = [
            d for d in diagnostics
            if d["file"].lower().replace("\\", "/").endswith(file)
            and d["range"]["start"] == {"line": line - 1, "character": 22}
            and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    replays[sha] = Counter(map(signature, diagnostics))
    print(sha, "all target matches", count)

assert sum((replays["3e6e26db5"] - replays["3a024b2f4"]).values()) == 4
assert not (replays["3a024b2f4"] - replays["3e6e26db5"])
runtime = json.loads((root / "prefect_connectors_reduced.json").read_text(encoding="utf-8"))
assert {r["id"] for r in runtime["results"]} == set(targets)
assert all(r["state_restored"] for r in runtime["results"])
assert all(e["dictionary_type"] == "dict" for e in runtime["events"]) and len(runtime["events"]) == 4
print("Four exact removals and reduced Pydantic witnesses verified.")
