import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-subtraction-independent-static.json")
runtime = load(here / "pandas-subtraction-independent-runtime.json")
coordinator = load(other / "pandas-stubs-subtraction-static.json")
audit = load(other / "pandas-stubs-subtraction-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-division.json")}
record = ledger[1490]
assert set(audit["ids"]) == {1490} and all(audit["checks"].values())
assert (record["proj"], record["kind"], record["attr"], record["attribution"], record["category"]) == (
    "pandas-stubs", "removed", "a07bbdeae", "exact", "unverified"
)
versions = static["versions"]
parent = Counter(map(tuple, versions["e4967c79c"]["original"]["diagnostics"]))
commit = Counter(map(tuple, versions["a07bbdeae"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert sum(removed.values()) == 1 and not added
target, count = next(iter(removed.items()))
assert count == 1 and target[0].endswith(record["file"].replace("/", "\\").lower())
assert target[1:3] == (record["line"], record["col"]) == (263, 23)
assert target[5:8] == ("error", "reportAssertTypeFailure", record["old"])
for sha, data in versions.items():
    assert all(data[k]["matches_coordinator_complete_multiset"] for k in ("original", "overlay", "witness"))
    cached = coordinator["builds"][sha]["cached"]
    assert cached is None if sha == "e4967c79c" else cached["full_multiset_equal"]
    original = Counter(tuple(d) for d in data["original"]["diagnostics"] if d[5] != "information")
    overlay = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert original == overlay
    info = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    assert {
        'Type of "left_ts" is "Series[Any]"',
        'Type of "s" is "datetime64[datetime]"',
        'Type of "left_ts - s" is "Series[Timedelta]"',
    } <= info
    witness = data["witness"]["diagnostics"]
    for line, rule in (
        (22, "reportOperatorIssue"), (26, "reportOperatorIssue"),
        (42, "reportIncompatibleMethodOverride"), (47, "reportIncompatibleMethodOverride"),
    ):
        assert any(d[1] == line and d[6] == rule for d in witness)
    assert not any(d[5] == "error" and 28 <= d[1] <= 39 for d in witness)
    assert not any(d[5] == "error" and d[1] >= 51 for d in witness)

assert runtime["all_runtime_observations_match_coordinator"]
assert runtime["original_test_passed_with_real_fixtures_and_check_twice"] == {
    "line": 263, "type": "Series", "dtype": "timedelta64[us]", "length": 3,
    "first_type": "Timedelta", "first_seconds": 3600.0,
}
assert len(runtime["successful_controls"]) == 2
assert len(runtime["failing_controls"]) == 4
assert all(d["exception"] == "TypeError" for d in runtime["failing_controls"])
assert len(runtime["subclass_controls"]) == 2
result = {
    "ids": [1490], "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "original_overlay_witness_complete_multisets_match_coordinator_all_builds": True,
        "three_cached_sweeps_match_and_parent_has_no_cached_sweep": True,
        "parent_commit_file_delta_is_only_target_removal": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "separate_expression_and_isolated_assertions_pass_all_builds": True,
        "incompatible_typed_series_and_subclass_controls_rejected_all_builds": True,
        "original_test_and_eight_runtime_controls_replayed": True,
    },
    "static": "pandas-subtraction-independent-static.json", "runtime": "pandas-subtraction-independent-runtime.json",
    "classification": "verified-expected",
    "qualification": (
        "The original timestamp fixture produces Timedelta values, and timestamp is the applicable "
        "declared overload. The file-specific old Any assertion mismatch remains unexplained. "
        "Other Series[Any] contents may fail, and the constructed counterexample subclasses "
        "are themselves rejected. Runtime pandas 3.1.1 differs from the 3.1.0 pin."
    ),
}
(here / "pandas-subtraction-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited subtraction identity and four-build controls.")
