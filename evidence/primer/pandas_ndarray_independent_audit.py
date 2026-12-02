import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-ndarray-independent-static.json")
runtime = load(here / "pandas-ndarray-independent-runtime.json")
coordinator = load(other / "pandas-stubs-ndarray-static.json")
audit = load(other / "pandas-stubs-ndarray-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-datetime.json")}
ids = {1285, 1413}
assert set(audit["ids"]) == ids and all(audit["checks"].values())
versions = static["versions"]
parent = Counter(map(tuple, versions["e4967c79c"]["original"]["diagnostics"]))
commit = Counter(map(tuple, versions["a07bbdeae"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert sum(removed.values()) == 3 and not added
for ident in ids | {1412}:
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
    info = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    assert 'Type of "df["col1"]" is "Series[Any]"' in info
    assert 'Type of "pd.Series()" is "Series[Any]"' in info
    inferred = "Any" if old else "ndarray[tuple[int], dtype[Any]]"
    assert f'Type of "df["col1"].unique()" is "{inferred}"' in info
    assert f'Type of "pd.Series().to_numpy()" is "{inferred}"' in info
    witness = data["witness"]["diagnostics"]
    at = lambda line, rule: [d for d in witness if d[1] == line and d[6] == rule]
    assert all(len(at(line, "reportAssertTypeFailure")) == int(old) for line in (17, 19, 58))
    assert len(at(24, "reportUnnecessaryIsInstance")) == int(not old)
    assert all(len(at(line, "reportAssignmentType")) == int(not old) for line in (48, 49))
    assert all(not at(line, "reportAssignmentType") for line in (50, 51))
    messages = {d[7] for d in witness if d[5] == "information"}
    assert 'Type of "timestamps.unique()" is "DatetimeArray"' in messages
    assert 'Type of "timedeltas.unique()" is "TimedeltaArray"' in messages
    assert any('Type of "timestamps.to_numpy()" is "ndarray[' in d for d in messages)
    assert any('Type of "timedeltas.to_numpy()" is "ndarray[' in d for d in messages)
    minimal = data["minimal"]["diagnostics"]
    assert sum(d[1] == 12 and d[6] == "reportAssertTypeFailure" for d in minimal) == int(old)
    assert any(d[1] == 11 and d[7] == f'Type of "value" is "{inferred}"' for d in minimal)

assert runtime["matrix_and_original_observations_match_coordinator"]
assert len(runtime["original_tests_passed_with_real_and_recording_check"]) == 2
assert len(runtime["cases"]) == 12
assert all(item["to_numpy_type"] == "ndarray" and item["to_numpy_ndim"] == 1 for item in runtime["cases"])
assert set(runtime["unique_tobytes_failures"]) == {"timestamp", "timedelta", "categorical", "nullable_integer"}
assert all(item["type"] == "AttributeError" for item in runtime["unique_tobytes_failures"].values())
assert "AttributeError" in runtime["minimal_stdout"]
result = {
    "ids": sorted(ids),
    "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "original_overlay_witness_complete_multisets_match_coordinator_all_builds": True,
        "three_cached_sweeps_match_and_parent_has_no_cached_sweep": True,
        "parent_commit_file_delta_two_targets_and_separate_1412": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "all_record_identity_fields_match_parent_removals": True,
        "concrete_unique_and_to_numpy_dtype_controls_confirmed": True,
        "both_original_tests_and_dtype_matrix_replayed": True,
        "minimal_unique_runtime_failure_replayed": True,
    },
    "static": "pandas-ndarray-independent-static.json",
    "runtime": "pandas-ndarray-independent-runtime.json",
    "minimal_unique": "pandas_unique_minimal.py",
    "typing_spec": "https://typing.python.org/en/latest/spec/overload.html#overload-call-evaluation",
    "classification": {"1285": "verified-regression", "1413": "verified-expected"},
    "qualification": (
        "The original numeric unique and empty to_numpy results are both ndarrays. Old Any already "
        "accepted invalid unique consumers; only the exact-type assertion mismatch is newly lost. "
        "The concrete timestamp/timedelta Series overloads demonstrate the ambiguity; categorical "
        "and nullable-integer runtime observations do not establish accurate existing stub overloads "
        "for those types. Runtime pandas 3.1.1 differs from the project's 3.1.0 pin."
    ),
}
(here / "pandas-ndarray-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited", len(ids), "record identities and four-build controls.")
