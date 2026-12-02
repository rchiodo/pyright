import hashlib
import json
import subprocess
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
static = load("openlibrary-independent-static.json")
runtime = load("openlibrary-query-dump-runtime.json")
minimal = load("openlibrary-query-dump-minimal-replay.json")
minimal_runtime = load("openlibrary-query-dump-minimal-runtime.json")
ledger = {r["id"]: r for r in load("verification.json")}
assert static["revision"] == "95e21d7884d8498b233565426182c6811ae526b9" and not static["status"]
for name, ids in (("query", [1259]), ("dump", [1260, 1261])):
    group = static["groups"][name]
    assert group["ids"] == ids and group["parent_to_change_exactly_ids"]
    assert hashlib.sha256(Path(group["source"]).read_bytes()).hexdigest() == group["source_sha256"]
    assert runtime["source_sha256"][group["source"]] == group["source_sha256"]
    for overlay in group["overlays"].values():
        assert hashlib.sha256(Path(overlay["path"]).read_bytes()).hexdigest() == overlay["sha256"]
    for sha, run in group["runs"].items():
        assert run["matches_cached_sweep"] is (None if name == "query" and sha == "543798c27" else True)
        for ident in ids:
            record = ledger[ident]
            assert record["proj"] == "openlibrary" and record["kind"] == "added"
            target = [d for d in run["original"]["diagnostics"]
                      if d["message"] == record["new"] and d["range"]["start"] ==
                      {"line": record["line"] - 1, "character": record["col"] - 1}]
            assert len(target) == (sha in ("cd578624f", "b57fefae2", "2981f9f1c"))

query = static["groups"]["query"]["runs"]
dump = static["groups"]["dump"]["runs"]
assert subprocess.check_output(["git", "rev-parse", "cd578624f^"], text=True).strip().startswith("543798c27")
assert subprocess.check_output(["git", "rev-parse", "b57fefae2^"], text=True).strip().startswith("bd343ad2a")
for sha, run in query.items():
    assert run["external_consumer"]["preserves_ordinary"] and len(run["external_consumer"]["reveals"]) == 1
    assert run["after_offset"]["preserves_ordinary"]
    assert len(run["after_offset"]["reveals"]) == (sha in ("cd578624f", "2981f9f1c"))
    assert run["after_assignment"]["preserves_ordinary"] == (sha in ("a28cce407", "543798c27"))
    assert not run["after_assignment"]["reveals"]
for sha, run in dump.items():
    assert run["reveal"]["preserves_ordinary"]
    reveals = run["reveal"]["reveals"]
    assert reveals[0] == 'Type of "data" is "Generator[list[bytes] | list[str], Any, None]"'
    expected = ("Generator[Unknown, Any, None]" if sha in ("a28cce407", "bd343ad2a")
                else "Generator[list[bytes] | list[str], Any, None]")
    assert reveals[1] == f'Type of "process(data)" is "{expected}"'

pagination = runtime["query"]["normal_pagination"]
assert [(item["total"], item["initial_offset"]) for item in pagination] == [
    (0, 0), (1, 0), (1000, 0), (1001, 0), (2000, 0), (1003, 2)
]
assert all(item["result_count"] == item["total"] - item["initial_offset"] for item in pagination)
assert all(call["result_type"] == "list" for item in pagination for call in item["len_calls"])
assert any(call["line"] == 207 for item in pagination for call in item["len_calls"])
assert runtime["query"]["malformed_datetime_response"]["error"]["traceback"][-1]["line"] == 204
assert runtime["query"]["iterator_returning_query_override"]["error"]["traceback"][-1]["line"] == 205
expected_dump = runtime["dump"]["stdin-cli"]["output"]
assert expected_dump and '"latest"' in expected_dump and '"first"' not in expected_dump
for name in ("stdin-cli", "text-path-cli", "gzip-path-cli", "text-stream"):
    witness = runtime["dump"][name]
    assert witness["output"] == expected_dump
    rows = [entry for entry in witness["trace"] if entry["line"] == 192]
    assert len(rows) == 2 and all(row["column_types"] == ["str"] * 5 for row in rows)
assert runtime["dump"]["binary-stream"]["error"]["traceback"][-1]["line"] == 113
custom = runtime["dump"]["custom-bytes-stream"]["error"]
assert custom["traceback"][-1]["line"] == 192 and custom["row"]["column_types"] == ["bytes"] * 5
assert hashlib.sha256(Path(minimal["source"]).read_bytes()).hexdigest() == minimal["source_sha256"]
assert minimal_runtime["source_sha256"] == minimal["source_sha256"]
assert minimal_runtime["query_count"] == 1001 and minimal_runtime["query_offsets"] == [0, 1000]
assert minimal_runtime["dump"] == "edition\t/books/1\t3\tnew\n"
for sha, run in minimal["builds"].items():
    relevant = [(d["range"]["start"]["line"] + 1, d.get("rule"))
                for d in run["diagnostics"] if d["range"]["start"]["line"] + 1 in (74, 105)]
    expected = ([] if sha in ("a28cce407", "543798c27") else [(74, "reportArgumentType")])
    if sha in ("b57fefae2", "2981f9f1c"):
        expected += [(105, "reportCallIssue"), (105, "reportArgumentType")]
    assert relevant == expected

output = {
    "bounded_compatibility_regression_ids": [1259, 1260, 1261],
    "checks": {
        "original_selected_files_match_available_cached_sweeps": True,
        "exact_parent_commit_deltas_contain_only_these_additions": True,
        "noninterfering_query_overlay_preserves_all_original_diagnostics": True,
        "interfering_query_assignment_overlay_not_used_as_evidence": True,
        "dump_overlay_preserves_all_original_diagnostics": True,
        "normal_query_pagination_and_dump_inputs_executed": True,
        "malformed_query_and_bytes_stream_controls_executed": True,
        "reduced_query_and_dump_reproduce_both_transitions_and_execute": True,
    },
    "qualifications": [
        "The candidate query's declared inferred union includes unsized alternatives; the new warning is "
        "false for the exercised documented key-only pagination path, not for arbitrary responses.",
        "The static exact parent query sweep is absent, but direct original-file replay succeeded.",
        "The commit-level mechanism for query inference changing remains unproven; reveal insertion at "
        "the assignment suppresses the warning and is not a valid unchanged diagnostic overlay.",
        "For dump, ordinary binary streams fail earlier, but a constructed bytes subclass reaches and fails "
        "the reported join; it is not correct to say bytes are universally impossible.",
        "Request, server and store boundaries were constructed; no production server, database, network "
        "or full dump ran. Unrelated imports were stubbed.",
        "Independent runtime was Python 3.11.15 and matched the primer's static Python 3.11 target.",
    ],
    "static": "openlibrary-independent-static.json",
    "runtime": "openlibrary-query-dump-runtime.json",
    "minimal": "openlibrary-query-dump-minimal-replay.json",
}
(here / "openlibrary-independent-audit.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Audited three bounded Open Library compatibility diagnostics and negative controls.")
