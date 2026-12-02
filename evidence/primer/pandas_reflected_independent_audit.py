import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-reflected-independent-static.json")
runtime = load(here / "pandas-reflected-independent-runtime.json")
coordinator = load(other / "pandas-stubs-reflected-static.json")
audit = load(other / "pandas-stubs-reflected-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-division.json")}
ids = {1535, 1536}
assert set(audit["ids"]) == ids and all(audit["checks"].values())
versions = static["versions"]
parent = Counter(map(tuple, versions["c2b4c6d71"]["original"]["diagnostics"]))
commit = Counter(map(tuple, versions["bcdd89225"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert not removed and sum(added.values()) == 2
for ident in ids:
    record = ledger[ident]
    assert (record["proj"], record["kind"], record["attr"], record["attribution"], record["category"]) == (
        "pandas-stubs", "added", "bcdd89225", "exact", "unverified"
    )
    matching = [
        item for item, count in added.items()
        if count == 1 and item[0].endswith(record["file"].replace("/", "\\").lower())
        and item[1:3] == (record["line"], record["col"]) and item[5] == "error"
        and item[6] == "reportUnnecessaryTypeIgnoreComment" and item[7] == record["new"]
    ]
    assert len(matching) == 1, (ident, matching)

for sha, data in versions.items():
    old = sha in ("a28cce407", "c2b4c6d71")
    assert all(data[k]["matches_coordinator_complete_multiset"] for k in ("original", "overlay", "noignore", "probe"))
    assert coordinator["builds"][sha]["cached"]["full_multiset_equal"]
    original = Counter(tuple(d) for d in data["original"]["diagnostics"] if d[5] != "information")
    overlay = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert original == overlay
    noignore = Counter(map(tuple, data["noignore"]["diagnostics"]))
    lost, gained = original - noignore, noignore - original
    if old:
        assert not lost and sum(gained.values()) == 2
        assert {d[1] for d in gained} == {572, 613}
        assert all(d[6] == "reportAssertTypeFailure"
                   and d[7] == '"assert_type" mismatch: expected "Timedelta" but received "timedelta"'
                   for d in gained)
    else:
        assert not gained and sum(lost.values()) == 2
        assert {d[1] for d in lost} == {572, 613}
        assert all(d[6] == "reportUnnecessaryTypeIgnoreComment" for d in lost)
    infos = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    expected = "timedelta" if old else "Timedelta"
    assert 'Type of "as_dt_timedelta" is "timedelta"' in infos and 'Type of "td" is "Timedelta"' in infos
    for op in ("+", "-"):
        assert f'Type of "as_dt_timedelta {op} td" is "{expected}"' in infos
        assert f'Type of "td {op} as_dt_timedelta" is "Timedelta"' in infos
    probe_errors = [(d[1], d[6]) for d in data["probe"]["diagnostics"] if d[5] == "error"]
    assert probe_errors == (
        [(10, "reportAssertTypeFailure"), (11, "reportAssertTypeFailure"),
         (14, "reportAssertTypeFailure"), (15, "reportAssertTypeFailure")]
        if old else
        [(12, "reportAssertTypeFailure"), (13, "reportAssertTypeFailure"),
         (14, "reportAssertTypeFailure"), (15, "reportAssertTypeFailure")]
    ), (sha, probe_errors)

assert runtime["all_runtime_observations_match_coordinator"]
assert {d["line"] for d in runtime["original_test_passed_with_real_check_twice"]} == {572, 613}
assert all(d["result_type"] == "Timedelta" for d in runtime["original_test_passed_with_real_check_twice"])
for op in ("add", "sub"):
    values = runtime["actual_vs_direct_calls"]
    assert values[f"{op}_operator"] == values[f"{op}_reflected_direct"]
    assert values[f"{op}_operator"]["type"] == "Timedelta"
    assert values[f"{op}_forward_direct"]["type"] == "timedelta"
    assert values[f"{op}_forward_direct"]["seconds"] == values[f"{op}_operator"]["seconds"]
assert runtime["same_type_and_inherited_subclass_controls"] == "all returned datetime.timedelta"
result = {
    "ids": sorted(ids), "parent": "c2b4c6d71", "commit": "bcdd89225",
    "checks": {
        "original_overlay_noignore_probe_complete_multisets_match_coordinator_all_builds": True,
        "four_cached_sweeps_match_complete_selected_file_multisets": True,
        "parent_commit_file_delta_is_only_two_target_additions": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "removing_ignores_exposes_exact_old_mismatches_and_no_new_mismatches": True,
        "original_test_and_reflected_dispatch_controls_replayed": True,
    },
    "static": "pandas-reflected-independent-static.json", "runtime": "pandas-reflected-independent-runtime.json",
    "classification": "verified-expected",
    "qualification": (
        "Verdict covers the original timedelta operands and controls, not every reflected operation. "
        "Runtime pandas 3.1.1 differs from the 3.1.0 pin; missing pytz was supplied from a separate session target."
    ),
}
(here / "pandas-reflected-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited reflected-operation identities and four-build controls.")
