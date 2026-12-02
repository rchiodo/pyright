import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-datetime-independent-static.json")
runtime = load(here / "pandas-datetime-independent-runtime.json")
coordinator = load(other / "pandas-stubs-datetime-static.json")
audit = load(other / "pandas-stubs-datetime-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-datetime.json")}
ids = {1408, 1409, 1410, 1411}
assert set(audit["ids"]) == ids and all(audit["checks"].values())
versions = static["versions"]
parent = Counter(map(tuple, versions["e4967c79c"]["original"]["diagnostics"]))
commit = Counter(map(tuple, versions["a07bbdeae"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert sum(removed.values()) == 4 and not added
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
    assert all(data[k]["matches_coordinator_complete_multiset"] for k in ("original", "overlay", "probe", "witness"))
    cached = coordinator["builds"][sha]["cached"]
    assert cached is None if sha == "e4967c79c" else cached["full_multiset_equal"]
    original = Counter(tuple(d) for d in data["original"]["diagnostics"] if d[5] != "information")
    overlay = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert original == overlay
    info = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    assert 'Type of "df["ts"]" is "Series[Any]"' in info
    inferred = "Any" if old else "CombinedDatetimelikeProperties"
    assert all(f'Type of "df["{col}"].dt" is "{inferred}"' in info for col in ("ts", "td"))
    assert f'Type of "df["ts"].dt.year" is "{"Any" if old else "Series[int]"}"' in info
    assert f'Type of "df["td"].dt.total_seconds()" is "{"Any" if old else "Series[float]"}"' in info
    witness = data["witness"]["diagnostics"]
    at = lambda line, rule: [d for d in witness if d[1] == line and d[6] == rule]
    assert all(len(at(line, "reportReturnType")) == 1 for line in (27, 34))
    assert all(len(at(line, "reportAssertTypeFailure")) == int(old) for line in (42, 46))
    assert all(len(at(line, "reportUnnecessaryIsInstance")) == int(not old) for line in (25, 32))
    assert len(at(38, "reportArgumentType")) == (0 if old else 2)
    assert all(len(at(line, "reportArgumentType")) == 1 for line in (64, 65))
    assert any(d[7] == f'Type of "descriptor.__get__(dynamic, Series)" is "{inferred}"' for d in witness)
    for expr, output in (
        ("descriptor.__get__(timestamps, Series)", "TimestampProperties"),
        ("descriptor.__get__(timedeltas, Series)", "TimedeltaProperties"),
        ("timestamps.dt", "TimestampProperties"), ("timedeltas.dt", "TimedeltaProperties"),
    ):
        assert any(d[7] == f'Type of "{expr}" is "{output}"' for d in witness)
    minimal = data["minimal"]["diagnostics"]
    assert sum(d[1] == 22 and d[6] == "reportAssertTypeFailure" for d in minimal) == int(old)
    assert sum(d[1] == 18 and d[6] == "reportArgumentType" for d in minimal) == int(not old)
    assert any(d[1] == 17 and d[7] == f'Type of "value" is "{inferred}"' for d in minimal)

assert runtime["original_test_passed_traced_and_untraced"] and runtime["target_observations_match_coordinator"]
assert len(runtime["target_observations"]) == 4 and all(
    not item["is_combined_instance"] for item in runtime["target_observations"]
)
assert runtime["witness_returns"] == {"timestamp_branch": 42, "timedelta_branch": 42, "consumers": [2025, 1.0]}
assert all(item["type"] == "AttributeError" for item in runtime["invalid_witness_failures"].values())
assert "valid 2025" in runtime["minimal_stdout"] and "AttributeError" in runtime["minimal_stdout"]
result = {
    "ids": sorted(ids),
    "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "original_overlay_probe_witness_complete_multisets_match_coordinator_all_builds": True,
        "three_cached_sweeps_match_and_parent_has_no_cached_sweep": True,
        "parent_commit_file_delta_only_four_record_removals": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "all_record_identity_fields_match_parent_removals": True,
        "dynamic_descriptor_and_concrete_controls_confirmed": True,
        "valid_consumers_false_branch_and_invalid_assert_controls_confirmed": True,
        "original_test_and_minimal_runtime_replayed": True,
    },
    "static": "pandas-datetime-independent-static.json",
    "runtime": "pandas-datetime-independent-runtime.json",
    "minimal": "pandas_datetime_minimal.py",
    "typing_spec": "https://typing.python.org/en/latest/spec/overload.html#overload-call-evaluation",
    "classification": "verified-regression",
    "qualification": (
        "The original Series[int]/Series[float] assertions agree with their selected runtime columns; "
        "old Any already accepted unsafe attribute accesses. This is a newly inaccurate exact result "
        "and newly accepted wrong assert_type, not a newly removed missing-attribute warning. The stub "
        "deliberately approximates the dynamic accessor with Combined. Runtime pandas 3.1.1 differs "
        "from the project's 3.1.0 pin."
    ),
}
(here / "pandas-datetime-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited", len(ids), "record identities and four-build controls.")
