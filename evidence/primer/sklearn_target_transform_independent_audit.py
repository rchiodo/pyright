import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
COORD = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
PROJECT = Path(r"Q:\src\primer-cmp\base\projects\scikit-learn")
TARGET = PROJECT / r"sklearn\compose\_target.py"
TRANSFORMER = PROJECT / r"sklearn\preprocessing\_function_transformer.py"


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


records = [record for record in load("verification.json") if record["id"] in range(714, 723)]
assert {record["id"] for record in records} == set(range(714, 723))
assert all(record["kind"] == "added" and record["attr"] == "b57fefae2" for record in records)
replay = load("sklearn-target-transform-independent-replay.json")
minimal = load("sklearn-target-transform-minimal-replay.json")
runtime = load("sklearn-target-transform-independent-runtime.json")
assert replay["ids"] == list(range(714, 723))
assert all(replay["probe"][revision]["matches_coordinator"] for revision in (
    "a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"
))
assert all(replay["overlays"][revision]["ordinary_matches_cached"]
           and replay["overlays"][revision]["matches_coordinator"]
           for revision in ("bd343ad2a", "b57fefae2"))
assert replay["cast"]["matches_coordinator"] and replay["cast"]["remaining_line_282_283_errors"] == 0
assert replay["source_sha256"][str(TARGET)] == runtime["source_sha256"][r"sklearn\compose\_target.py"]
assert replay["source_sha256"][str(TRANSFORMER)] == runtime["source_sha256"][r"sklearn\preprocessing\_function_transformer.py"]
probe = COORD / "sklearn_target_transform_user_probe.py"
assert replay["source_sha256"][str(probe)] == runtime["typed_control_sha256"]
minimal_probe = HERE / "sklearn_target_transform_minimal_probe.py"
assert hashlib.sha256(minimal_probe.read_bytes()).hexdigest() == runtime["minimal_probe_sha256"]

expected_types = ("str", "tuple[str, str]", "tuple[Unknown, Unknown | Any]")
expected_errors = {
    (line, f'Cannot access attribute "{attribute}" for class "{name}"')
    for line, attribute in ((21, "ndim"), (22, "shape"), (23, "squeeze"))
    for name in expected_types
}
for revision, changed in (
    ("a28cce407", False), ("bd343ad2a", False), ("b57fefae2", True), ("2981f9f1c", True)
):
    diagnostics = minimal[revision]["result"]["generalDiagnostics"]
    reveals = [item["message"] for item in diagnostics if item["severity"] == "information"]
    assert len(reveals) == 2
    expected_reveal = (
        'Type of "result" is "Unknown | str | tuple[str, str] | Any | tuple[Unknown, Unknown | Any]"'
        if changed else 'Type of "result" is "Unknown"'
    )
    assert reveals == [expected_reveal, expected_reveal]
    valid_errors = [
        item for item in diagnostics
        if item["severity"] == "error" and item["range"]["start"]["line"] + 1 in (21, 22, 23)
    ]
    assert all(item.get("rule") == "reportAttributeAccessIssue" for item in valid_errors)
    assert {(item["range"]["start"]["line"] + 1, item["message"].splitlines()[0]) for item in valid_errors} == (
        expected_errors if changed else set()
    )
    invalid_errors = [item for item in diagnostics if item["severity"] == "error"
                      and item["range"]["start"]["line"] + 1 == 30]
    assert len(invalid_errors) == (3 if changed else 0)

assert runtime["minimal_outcomes"]["valid"] == "passed"
assert runtime["minimal_outcomes"]["invalid"] == {"exception": "AttributeError", "line": 30}
for name in ("default", "identity", "sqrt"):
    assert runtime["outcomes"][name] == {"passed": True}
for prefix, attribute, line in (("", "ndim", 282), ("ndim_", "shape", 282), ("shaped_", "squeeze", 283)):
    for suffix in ("string", "string_tuple", "array_tuple"):
        outcome = runtime["outcomes"][prefix + suffix]
        assert outcome["exception"] == "AttributeError" and attribute in outcome["message"]
        assert outcome["file"] == str(TARGET) and outcome["line"] == line
checks = [event for event in runtime["events"] if event["kind"] == "validation_branch"]
assert len(checks) == 24 and all(
    event["X_type"] == "ndarray" and event["y"] == "no_validation"
    and not event["no_val_X"] and event["no_val_y"] and not event["skip_check_array"]
    for event in checks
)

result = {
    "ids": list(range(714, 723)),
    "verdict": "bounded compatibility regression",
    "attribution": "bd343ad2a -> b57fefae2 (#11953)",
    "primer_change": {"added": 9, "removed": 0},
    "original_68_file_parent_candidate_multisets_match": True,
    "minimal_valid_caller_errors": {
        "a28cce407": 0, "bd343ad2a": 0, "b57fefae2": 9, "2981f9f1c": 9
    },
    "minimal_valid_runtime": runtime["minimal_outcomes"]["valid"],
    "minimal_invalid_runtime": runtime["minimal_outcomes"]["invalid"],
    "invalid_callbacks_accepted_at_untyped_api_on_all_four_builds": True,
    "invalid_callback_outcomes": {name: outcome for name, outcome in runtime["outcomes"].items()
                                  if name not in ("default", "identity", "sqrt")},
    "validator_check_array_branch_visits": len(checks),
    "limitations": [
        "These are false positives for the witnessed documented valid identity/ndarray paths, not all callbacks.",
        "String and tuple callbacks violate the documented two-dimensional-array return contract but are accepted by the untyped API and can fail at the reported sites.",
        "The cast experiment establishes dependence on the widened transformer input, not a particular Pyright cache mechanism or a valid general fix.",
        *runtime["limitations"],
    ],
    "evidence": [
        "sklearn_target_transform_independent_replay.py", "sklearn-target-transform-independent-replay.json",
        "sklearn_target_transform_minimal_probe.py", "sklearn_target_transform_minimal_replay.py",
        "sklearn-target-transform-minimal-replay.json", "sklearn_target_transform_independent_runtime.py",
        "sklearn-target-transform-independent-runtime.json", "sklearn-target-transform-audit.json",
        "sklearn-squeeze-audit.json",
    ],
}
(HERE / "sklearn-target-transform-independent-audit.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Target transformer audit passed:", result["verdict"], result["ids"])
