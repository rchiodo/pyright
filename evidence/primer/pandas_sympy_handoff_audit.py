import json
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda p: json.loads(p.read_text(encoding="utf-8"))
records = {r["id"]: r for r in load(here / "attributed.json")}
pandas = load(here / "pandas-object-subtraction-independent-static.json")
pandas_rt = load(here / "pandas-object-subtraction-independent-runtime.json")
pa = load(other / "pandas-stubs-object-subtraction-audit.json")
assert pandas["id"] == 1524 and pa["ids"] == [1524]
assert pa["ledger_attribution"] == records[1524]["attr"] == "361c8ffc3"
assert pa["corrected_disappearance_commit"] == "a07bbdeae"
assert pa["corrected_disappearance_parent"] == "e4967c79c"
assert all(pa["checks"].values())
assert all(x["matches_coordinator_complete_multiset"] for v in pandas["versions"].values() for x in v.values())
for name, suffix in (("7104312c0", '"Any"'), ("361c8ffc3", '"Series[Any]"'),
                     ("e4967c79c", '"Series[Any]"')):
    ds = pandas["versions"][name]["original"]["diagnostics"]
    assert len([d for d in ds if d[1] == 1759 and d[6] == "reportAssertTypeFailure"
                and d[7].endswith(suffix)]) == 1
for name in ("a07bbdeae", "2981f9f1c"):
    v = pandas["versions"][name]
    assert not [d for d in v["original"]["diagnostics"] if d[1] == 1759]
    assert any(d[7] == 'Type of "s4 - td1" is "Series[Timestamp]"' for d in v["overlay"]["diagnostics"])
    assert any(d[1] == 75 and d[6] == "reportAssignmentType" for d in v["probe"]["diagnostics"])
    assert any(d[1] == 78 and d[6] == "reportReturnType" for d in v["probe"]["diagnostics"])
    assert not [d for d in v["probe"]["diagnostics"] if d[1] == 76 and d[6] == "reportAssertTypeFailure"]
assert pandas_rt["all_runtime_observations_match_coordinator"]
assert pandas_rt["original_test_passed_twice"][0]["result_first_type"] == "Timestamp"
controls = {x["case"]: x for x in pandas_rt["controls"]}
assert controls["timedelta"]["result_first_type"] == "Timedelta"
assert controls["python_date"]["result_first_type"] == "date"
assert controls["integer"]["exception"] == "TypeError"
assert pandas_rt["constructed_consumer_failure"]["exception"] == "AttributeError"

ids = set(range(3367, 3372))
sym = load(here / "sympy-multivariate-independent-audit.json")
sym_rt = load(here / "sympy-multivariate-runtime.json")
branch = load(here / "sympy-expectation-branch-independent-static.json")
branch_rt = load(here / "sympy-expectation-branch-independent-runtime.json")
assert set(sym["undetermined_ids"]) == set(branch["ids"]) == ids
assert set(sym_rt["line_hits"]) == {"49", "50", "51", "61", "65"}
assert all(sym_rt["line_hits"].values())
assert all(x["matches_coordinator_complete_multiset"] for x in branch["versions"].values())
for name in ("a28cce407", "bd343ad2a"):
    assert branch["versions"][name]["summary"]["errorCount"] == 0
for name in ("b57fefae2", "2981f9f1c"):
    assert branch["versions"][name]["summary"]["errorCount"] == 9
for identifier in ids:
    record = records[identifier]
    assert record["proj"] == "sympy" and record["attr"] == "b57fefae2" and record["kind"] == "added"
    assert sym["identities"][str(identifier)]["new"] == record["new"]
assert branch_rt["all_branch_observations_match_coordinator"]
for name in ("original_X", "original_m1_X2", "original_A2_m1_B2_X2"):
    case = branch_rt["runtime"][name]
    assert case["input"]["is_matrix"] and case["input"]["is_random"]
    assert case["result"]["type"].endswith(".ExpectationMatrix")
    assert len(case["factory_returns"]) == 2
assert sym_rt["generic_factory_controls"]["scalar_missing_shape_rows_cols"]
assert sym_rt["generic_factory_controls"]["basic_missing_expand"]

result = {
    "pandas_id": 1524, "sympy_ids": sorted(ids),
    "pandas_first_message_change": "361c8ffc3",
    "pandas_actual_disappearance": "a07bbdeae",
    "checks": {
        "pandas_six_builds_match_all_independent_and_coordinator_multisets": True,
        "pandas_original_parent_commit_disappearance_and_reveal_verified": True,
        "pandas_timedelta_result_newly_rejected_and_wrong_timestamp_assertion_accepted": True,
        "pandas_original_test_and_typed_and_invalid_runtime_controls_run": True,
        "sympy_original_and_matrix_inputs_replay_and_execute": True,
        "sympy_generic_scalar_and_basic_controls_support_new_checks": True,
        "sympy_four_static_builds_match_coordinator": True,
    },
    "limitations": [
        "Pandas runtime 3.1.1 differs from the fixture's 3.1.0 pin; pytz was session-local.",
        "The old Any already allowed the failing timestamp-only consumer.",
        "SymPy matrix warnings are bounded compatibility regressions, not proof the generic alternatives are impossible.",
        "SymPy generic scalar and Basic warnings catch genuine errors; its version shim is in memory.",
    ],
}
(here / "pandas-sympy-handoff-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Audited pandas ID 1524 and SymPy IDs 3367–3371.")
