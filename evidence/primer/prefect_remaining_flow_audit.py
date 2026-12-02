import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
COORDINATOR = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
SWEEPS = Path(r"Q:\src\primer-cmp\sweep")
PROJECT = Path(r"Q:\src\primer-cmp\base\projects\prefect")
IDS = {909, 910, 911, 912, 1091}
SHAS = ("a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


records = [record for record in load(HERE / "attributed.json") if record["id"] in IDS]
assert {record["id"] for record in records} == IDS
assert all(record["proj"] == "prefect" and record["kind"] == "added"
           and record["attr"] == "a07bbdeae" for record in records)
paths = {sha: SWEEPS / sha / "prefect.json" for sha in SHAS}
paths["e4967c79c"] = COORDINATOR / "prefect-replay-parent.json"
snapshots = {sha: load(path) for sha, path in paths.items()}
assert all(snapshot["summary"]["filesAnalyzed"] == 51 for snapshot in snapshots.values())

identities = {}
for record in records:
    versions = {}
    for sha, snapshot in snapshots.items():
        candidates = [
            item for item in snapshot["generalDiagnostics"]
            if item["file"].lower().replace("\\", "/").endswith(record["file"].lower())
            and item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
            and item.get("rule") == record["new_rule"]
            and item["message"] == record["new"]
        ]
        assert len(candidates) == int(sha in SHAS[2:]), (record["id"], sha, candidates)
        if candidates:
            assert candidates[0]["severity"] == "error"
        versions[sha] = candidates
    assert versions[SHAS[2]][0]["range"] == versions[SHAS[3]][0]["range"]
    identities[record["id"]] = {
        "file": record["file"], "line": record["line"], "col": record["col"],
        "rule": record["new_rule"], "message": record["new"], "versions": versions,
    }

replay = load(HERE / "prefect_remaining_flow_probe-independent-replay.json")
assert replay["probe_sha256"] == digest(Path(replay["probe"]))
assert replay["config_sha256"] == digest(Path(replay["config"]))
assert set(replay["builds"]) == set(SHAS)
for sha, build in replay["builds"].items():
    assert build["result"]["summary"]["filesAnalyzed"] == 1 and not build["stderr"]
    diagnostics = build["result"]["generalDiagnostics"]
    at = lambda line: [item for item in diagnostics if item["range"]["start"]["line"] + 1 == line]
    later = sha in SHAS[2:]
    assert [item["message"] for item in at(39)] == [
        'Type of "guarded" is "None"' if later else 'Type of "guarded" is "Any"'
    ]
    assert [item["message"] for item in at(44)] == [
        'Type of "dynamic_result" is "None"' if later else 'Type of "dynamic_result" is "Any"'
    ]
    assert len(at(40)) == len(at(45)) == len(at(46)) == int(later)
    assert [item["message"] for item in at(54)] == ['Type of "typed" is "Result"']
    assert [item["message"] for item in at(59)] == ['Type of "invalid" is "None"']
    assert len(at(60)) == 1 and at(60)[0]["rule"] == "reportAttributeAccessIssue"

runtime = load(HERE / "prefect-remaining-flow-runtime.json")
assert runtime["project_revision"] == "6bc6ba28868ca67d99d42329361fbda60cdbe85a"
assert {event["id"] for event in runtime["target_visits"]} == IDS
assert len(runtime["target_visits"]) == len(IDS)
assert all(not event["is_none"] for event in runtime["target_visits"])
assert {event["id"]: event["type"] for event in runtime["target_visits"]} == {
    909: "ContainerClient", 910: "BlobClient", 911: "BlobClient", 912: "Series", 1091: "Mock",
}
assert set(runtime["guard_rejects_none"]) == {"test_get_blob_container_client", "test_get_blob_client"}
assert runtime["dbt_mock_callbacks"] == 1
for name, path in {
    "flows": r"src\prefect\flows.py",
    "credentials": r"src\integrations\prefect-azure\prefect_azure\credentials.py",
    "azure_tests": r"src\integrations\prefect-azure\tests\test_credentials.py",
    "azure_fixtures": r"src\integrations\prefect-azure\tests\conftest.py",
    "dask_tests": r"src\integrations\prefect-dask\tests\test_task_runners.py",
    "dbt_runner": r"src\integrations\prefect-dbt\prefect_dbt\core\runner.py",
    "dbt_tests": r"src\integrations\prefect-dbt\tests\core\test_runner.py",
}.items():
    assert runtime["source_sha256"][name] == digest(PROJECT / path)

audit = {
    "ids": sorted(IDS),
    "classification": "qualified-compatibility-regression",
    "records": identities,
    "snapshots": {sha: {"path": str(path), "sha256": digest(path), "files_analyzed": 51}
                  for sha, path in paths.items()},
    "exact_parent_to_revert_target_transition": True,
    "source_importing_probe_shows_any_to_none": True,
    "typed_result_and_known_none_controls_preserved": True,
    "original_selected_test_bodies_reached_all_five_targets": True,
    "real_azure_client_classes_reject_none": True,
    "runtime": str(HERE / "prefect-remaining-flow-runtime.json"),
    "runtime_source_sha256_matches": True,
    "probe": str(HERE / "prefect_remaining_flow_probe-independent-replay.json"),
    "limitations": runtime["limitations"] + [
        "The 51-file sweeps are not full-project analyses.",
        "Azure class and Dask runtime versions were installed in scratch and were not part of the primer environment.",
        "These five false warnings follow the intentional overload-materialization revert; they do not prove an unconditional typing-spec violation.",
    ],
}
(HERE / "prefect-remaining-flow-audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
print("Verified exact identities and bounded runtime controls:", sorted(IDS))
