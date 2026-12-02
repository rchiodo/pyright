import hashlib
import json
import subprocess
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
groups = {name: load(f"spark-{name}-independent-static.json")
          for name in ("state", "client", "kafka", "index", "timestamp-probe")}
runtime = load("spark-state-kafka-index-independent-runtime.json")
minimal = load("spark-kafka-minimal-replay.json")
ledger = {r["id"]: r for r in load("verification.json")}
assert {name: item["ids"] for name, item in groups.items()} == {
    "state": [3499], "client": [3500], "kafka": [3557], "index": [3483], "timestamp-probe": []
}
for name, group in groups.items():
    assert hashlib.sha256(Path(group["source"]).read_bytes()).hexdigest() == group["source_sha256"]
    assert runtime["source_sha256"][group["source"]] == group["source_sha256"]
    assert hashlib.sha256(Path(group["overlay"]).read_bytes()).hexdigest() == group["overlay_sha256"]
    for sha, run in group["runs"].items():
        assert run["matches_handoff"]
        missing = name == "client" and sha == "b2df5a4fc"
        assert run["cached_missing"] == run["cached_extra"] == (None if missing else 0)
        assert run["overlay_preserves_diagnostics"] == (name != "timestamp-probe")
    if group["ids"]:
        assert group["parent_to_change_exactly_ids"]


def git(*args):
    return subprocess.check_output(["git", "--no-pager", *args], text=True).strip().splitlines()


assert git("rev-parse", "d95fe63b7^")[0].startswith("ff00b031c")
assert git("rev-parse", "b059e5b85^")[0].startswith("e80c92027")
state_diff = git("diff", "--name-only", "6ecfcaf52", "ff00b031c")
index_diff = git("diff", "--name-only", "a437ed124", "e80c92027")
assert state_diff and all(name.startswith((".github/", "docs/", "build/benchmark/")) for name in state_diff)
assert index_diff == ["build/azuredevops/azure-pipelines-release.yml", "build/azuredevops/azure-pipelines.yml"]
assert git("rev-parse", "3fa4803aa^")[0].startswith("b2df5a4fc")
assert git("rev-parse", "81d8253e1^")[0].startswith("361c8ffc3")
for ident, kind, sha in ((3483, "changed", "b059e5b85"), (3499, "removed", "d95fe63b7"),
                         (3500, "changed", "3fa4803aa"), (3557, "added", "81d8253e1")):
    record = ledger[ident]
    assert (record["proj"], record["kind"], record["attr"]) == ("spark", kind, sha)

for sha, run in groups["state"]["runs"].items():
    assert len(run["reveals"]) == (2 if sha in ("a28cce407", "6ecfcaf52") else 1)
for sha, run in groups["client"]["runs"].items():
    result_type = "str | Any | None" if sha in ("a28cce407", "b2df5a4fc") else "str | bytes | Any | None"
    assert run["reveals"] == [f'Type of "self.utf8_deserializer.loads(self.sockfile)" is "{result_type}"']
assert '"None" is not assignable' in ledger[3500]["old"]
assert '"bytes" is not assignable' in ledger[3500]["new"]
assert "Index*" not in ledger[3483]["old"] and "Index*" in ledger[3483]["new"]
for sha, run in groups["timestamp-probe"]["runs"].items():
    diagnostics = run["overlay"]["diagnostics"]
    errors = {(d["range"]["start"]["line"] + 1, d.get("rule")) for d in diagnostics
              if d["severity"] == "error"}
    assert {(304, "reportIncompatibleMethodOverride"), (324, "reportArgumentType")} <= errors
    assert run["reveals"] == ['Type of "group._timeout_timestamp" is "int"']
assert hashlib.sha256(Path(minimal["source"]).read_bytes()).hexdigest() == minimal["source_sha256"]
for sha, run in minimal["builds"].items():
    errors = [(d["range"]["start"]["line"] + 1, d.get("rule"), d["message"])
              for d in run["diagnostics"] if d["severity"] == "error"]
    invalid = (10, "reportCallIssue", 'No parameter named "nonexistent_timeout_ms"')
    expected = ([invalid] if sha in ("a28cce407", "361c8ffc3")
                else [(7, "reportCallIssue", 'No parameter named "api_version_auto_timeout_ms"'), invalid])
    assert errors == expected

timestamps = runtime["timestamps"]
assert timestamps[0]["input"] == "integer" and timestamps[0]["stored_type"] == "int"
assert all(entry["stored_type"] == "float" and "bit_length" in entry["int_consumer_error"]
           for entry in timestamps[1:])
assert timestamps[1]["input"] == "datetime" and not timestamps[1]["is_int"]
assert timestamps[2]["input"] == "artificial_int_date" and timestamps[2]["is_int"] and timestamps[2]["is_datetime"]
assert [entry["type"] for entry in runtime["receives"]] == ["str", "NoneType", "bytes"]
assert [entry["unicode"] for entry in runtime["receives"]] == [True, True, False]
assert runtime["kafka_python_ng"] == "2.2.3"
assert runtime["kafka_events"] == [
    {"bootstrap_servers": "test-broker:9092", "request_timeout_ms": 10000,
     "api_version_auto_timeout_ms": 10000},
    {"check_version_seconds": 10.0},
]
assert "nonexistent_timeout_ms" in runtime["invalid_kafka_config"]
for line in ("95", "99"):
    assert runtime["index_results"][line]["status"] == "boundary"
    assert runtime["index_results"][line]["pandas_result"] == [["b", "y", 2], ["c", "z", 3]]
assert runtime["index_results"]["105"]["status"] == "other must be a MultiIndex or a list of tuples"

output = {
    "expected_ids": [3483, 3500],
    "bounded_compatibility_regression_ids": [3557],
    "unverified_ids": [3499],
    "checks": {
        "all_original_file_replays_match_available_cached_sweeps": True,
        "target_parent_or_source_equivalent_predecessor_deltas_exact": True,
        "exact_parent_identity_and_predecessor_non_analyzer_diffs_recorded": True,
        "index_and_client_changes_only_existing_message_details": True,
        "kafka_minimal_and_invalid_keyword_control_match_four_builds": True,
        "datetime_branch_and_static_invalid_input_controls_executed": True,
        "client_null_and_nondefault_bytes_runtime_cases_executed": True,
        "real_kafka_constructor_and_bounded_index_boundary_executed": True,
    },
    "non_analyzer_predecessor_diffs": {"state": state_diff, "index": index_diff},
    "qualifications": [
        "ID 3499 remains undetermined: datetime reaches a float-producing branch but violates the declared int "
        "input; an int subclass spoofing __class__ also reaches it but is itself diagnosed on all builds.",
        "No sweep was available for the exact client parent, whose direct replay nevertheless reproduced the "
        "old complete selected-file multiset.",
        "ID 3483's original from_tuples warning remains; conditional starred Index alternatives reflect "
        "the narrowed declared Self, not a new rejected use.",
        "ID 3500's original warning remains valid for None with the default deserializer; bytes requires "
        "switching the public deserializer to use_unicode=False.",
        "Kafka 2.2.3 ng accepts the original keyword, but transport and controller were faked and no broker ran.",
        "Index cases use original operands and a patched pre-JVM boundary; no distributed Spark test ran.",
        "Runtime Python 3.12.13, pandas 2.3.3, NumPy 2.5.5 and Arrow 18.1.0; static primer Python 3.11.",
    ],
}
(here / "spark-state-kafka-index-independent-audit.json").write_text(
    json.dumps(output, indent=2) + "\n", encoding="utf-8"
)
print("Audited two Spark message changes, one Kafka compatibility diagnostic and one unresolved removal.")
