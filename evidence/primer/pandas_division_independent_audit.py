import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-division-independent-static.json")
runtime = load(here / "pandas-division-independent-runtime.json")
coordinator = load(other / "pandas-stubs-division-static.json")
audit = load(other / "pandas-stubs-division-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-ndarray-quantile.json")}
ids = {1317, 1503}
assert set(audit["ids"]) == ids and all(audit["checks"].values())
versions = static["versions"]
parent = Counter(map(tuple, versions["e4967c79c"]["original"]["diagnostics"]))
commit = Counter(map(tuple, versions["a07bbdeae"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert sum(removed.values()) == 19 and not added
for ident in ids:
    record = ledger[ident]
    assert (record["proj"], record["kind"], record["attr"], record["attribution"], record["category"]) == (
        "pandas-stubs", "removed", "a07bbdeae", "exact", "unverified"
    )
    matching = [
        item for item, count in removed.items()
        if count == 1 and item[0].endswith(record["file"].replace("/", "\\").lower())
        and item[1] == record["line"] and item[2] == record["col"] and item[5] == "error"
        and item[6] == "reportAssertTypeFailure" and item[7] == record["old"]
    ]
    assert len(matching) == 1, (ident, matching)

for sha, data in versions.items():
    old = sha in ("a28cce407", "e4967c79c")
    assert all(data[k]["matches_coordinator_complete_multiset"] for k in ("original", "overlay", "witness"))
    cached = coordinator["builds"][sha]["cached"]
    assert cached is None if sha == "e4967c79c" else cached["full_multiset_equal"]
    original = Counter(tuple(d) for d in data["original"]["diagnostics"] if d[5] != "information")
    overlay = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert original == overlay
    info = [d for d in data["overlay"]["diagnostics"] if d[5] == "information"]
    for folder, typ in (("indexes", "Index"), ("series", "Series")):
        messages = {d[7] for d in info if f"\\{folder}\\" in d[0]}
        assert f'Type of "left_i" is "{typ}[Any]"' in messages
        assert f'Type of "left_i / b" is "{"Any" if old else f"{typ}[Any]"}"' in messages
    witness = data["witness"]["diagnostics"]
    at = lambda line, rule: [d for d in witness if d[1] == line and d[6] == rule]
    assert all(len(at(line, "reportAssertTypeFailure")) == int(old) for line in (13, 14))
    assert all(not at(line, "reportAssignmentType") for line in (15, 16, 17, 18))
    messages = {d[7] for d in witness if d[5] == "information"}
    for expected in (
        'Type of "index_int / divisor" is "Index[float]"',
        'Type of "index_float / divisor" is "Index[float]"',
        'Type of "index_complex / divisor" is "Index[complex]"',
        'Type of "series_int / divisor" is "Series[float]"',
        'Type of "series_float / divisor" is "Series[float]"',
        'Type of "series_complex / divisor" is "Series[complex]"',
        'Type of "index / divisor" is "Never"',
        'Type of "series / divisor" is "Never"',
    ):
        assert expected in messages

assert runtime["matrix_and_original_observations_match_coordinator"]
assert len(runtime["both_original_tests_passed_with_real_fixture_and_check"]) == 2
assert len(runtime["cases"]) == 10
assert all(item["observation"]["dtype"] == "float64"
           and item["observation"]["middle_is_positive_infinity"]
           for item in runtime["both_original_tests_passed_with_real_fixture_and_check"])
cases = {(item["container"], item["case"]): item for item in runtime["cases"]}
for name in ("Index", "Series"):
    assert all(cases[name, dtype]["matches_container"] for dtype in ("integer", "float", "complex"))
    assert cases[name, "bool"]["exception"] == "NotImplementedError"
    assert "TypeError" in cases[name, "timedelta"]["exception"]
result = {
    "ids": sorted(ids), "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "original_overlay_witness_complete_multisets_match_coordinator_all_builds": True,
        "three_cached_sweeps_match_and_parent_has_no_cached_sweep": True,
        "parent_commit_file_delta_has_19_removals_including_both_targets": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "both_record_identity_fields_match_parent_removals": True,
        "ambiguous_container_outputs_and_typed_bool_controls_confirmed": True,
        "both_original_tests_and_ten_runtime_controls_replayed": True,
    },
    "static": "pandas-division-independent-static.json", "runtime": "pandas-division-independent-runtime.json",
    "classification": "verified-expected",
    "qualification": (
        "Both classifications concern the original integer-container expressions, not all "
        "Series[Any] or Index[Any] inputs; bool/bool and timedelta/bool controls raise. "
        "Runtime pandas 3.1.1 differs from the project's 3.1.0 pin."
    ),
}
(here / "pandas-division-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited", len(ids), "division identities and four-build controls.")
