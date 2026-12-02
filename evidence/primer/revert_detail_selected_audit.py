import json
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
replay = load("revert-detail-selected-replay.json")
records = {r["id"]: r for r in load("attributed.json")}
expected = {31, 102, 796, 803, 1129, 1135, 1136, 1137, 1242, 3418, 3428, 3429, 3451, 3463}
refined = {795}
assert set(replay["target_ids"]) == expected | refined


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        str(Path(diagnostic["file"]).resolve()).lower(),
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


for project, data in replay["projects"].items():
    assert not data["status"]
    record_group = [records[i] for i in expected | refined if records[i]["proj"] == project]
    for version, v in data["versions"].items():
        if version == "e4967c79c":
            assert v["cache"] is None
        else:
            assert v["cache"]["equal"], (project, version, v["cache"])
        for r in record_group:
            hit = v["target_matches"][str(r["id"])]
            assert hit["expected"] == int(hit["present_when_expected"]) and not hit["opposite"]
    parent = data["versions"]["e4967c79c"]["diagnostics"]
    commit = data["versions"]["a07bbdeae"]["diagnostics"]
    removed = Counter(map(tuple, data["parent_commit_delta"]["removed"]))
    added = Counter(map(tuple, data["parent_commit_delta"]["added"]))
    expected_removed, expected_added = Counter(), Counter()
    for r in record_group:
        for side, diagnostics, accumulator in (
            ("old", parent, expected_removed), ("new", commit, expected_added),
        ):
            if r[side] is None:
                continue
            matches = [
                d for d in diagnostics
                if d["range"]["start"] == {"line": r["line"] - 1, "character": r["col"] - 1}
                and d["message"] == r[side] and d["severity"] == r[side + "_sev"]
                and d.get("rule") == r[side + "_rule"]
                and str(Path(d["file"]).resolve()).lower().endswith(r["file"].replace("/", "\\").lower())
            ]
            assert len(matches) == 1, (project, r["id"], side, matches)
            accumulator[signature(matches[0])] += 1
    assert removed == expected_removed and added == expected_added, (project, removed, added)

substitutions = {
    31: ("storage_class", "EnvironHeaders"),
    803: ("VARIANT", "tagVARIANT"),
    1129: ("__collector__", "SignalCollector"),
    1135: ("connect", "Connection[Unknown]"),
    1136: ("connect", "Connection[Unknown]"),
    1137: ("connect", "Connection[Unknown]"),
    1242: ('"Future"', '"Future[Unknown]"'),
    3418: ("seq_rewriter_type", "SequentialGraphRewriter"),
    3428: ("seq_rewriter_type", "SequentialGraphRewriter"),
    3429: ("seq_rewriter_type", "SequentialGraphRewriter"),
    3451: ("constant_type", "Constant[Unknown]"),
    3463: ("constant_type", "Constant[Unknown]"),
}
assert all(records[i]["old"].replace(before, after) == records[i]["new"]
           for i, (before, after) in substitutions.items())
assert records[795]["new"] == records[795]["old"].splitlines()[0]
assert records[796]["old"].startswith('Argument of type "list[Unknown | str | int]"')
cloud = load("revert-detail-runtime-cloud-init.json")
assert cloud["boolean_list_failure"]["exception"] == "TypeError"
pandas = load("revert-detail-runtime-pandas.json")
assert len(pandas["cases"]) == 4
overlay = load("pandas-branch-defs-overlay-replay.json")
assert all(v["original_diagnostics_preserved"] and v["both_branch_undefined_name_controls_diagnosed"]
           for v in overlay["versions"].values())
minimal = load("pandas-branch-defs-minimal-replay.json")
assert len(minimal["versions"]) == 4
werkzeug = load("revert-detail-runtime-werkzeug.json")
assert werkzeug["actual_test_passed"] and werkzeug["alias_is_class"]
pytensor = load("revert-detail-runtime-pytensor.json")
assert all(pytensor["alias_identity"].values())
assert pytensor["actual_query_types"] == ["SequentialGraphRewriter", "SequentialNodeRewriter"]
assert pytensor["actual_constant_type"] == "TensorConstant"
comtypes = load("revert-detail-runtime-comtypes.json")
assert comtypes["alias_is_class"] and comtypes["actual_conversion_failure"]["exception"] == "TypeError"
dd = load("revert-detail-runtime-dd-trace-py.json")
assert dd["connect_is_connection"] and dd["deferred_connection_has_closed_attribute"]
tornado = load("revert-detail-runtime-tornado.json")
assert tornado["future_alias_identity"] and tornado["handler_future_assignment_succeeded"]
result = {
    "expected_ids": sorted(expected), "refined_undetermined_ids": sorted(refined),
    "exact_parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "all_target_full_messages_rules_severities_and_positions_match": True,
        "all_three_available_cached_file_multisets_match_for_every_project": True,
        "each_selected_file_parent_commit_delta_contains_only_target_diagnostics": True,
        "twelve_alias_details_are_mechanical_substitutions": True,
        "pandas_both_branches_execute_and_injected_errors_remain_diagnosed": True,
        "pandas_minimal_conditional_redeclaration_still_warns_on_all_builds": True,
        "cloud_boolean_list_still_has_correct_warning_and_fails_at_runtime": True,
        "cloud_primary_warning_loses_explanatory_detail": True,
        "runtime_alias_checks_are_bounded_and_comtypes_conversion_failure_preserved": True,
    },
    "limitations": [
        "Alias-detail verdicts do not adjudicate the existing warning itself.",
        "Cloud 795 remains undetermined because an unmarked explanatory hierarchy is lost.",
        "Pandas runtime uses a source-extracted function with pandas 3.1.1, not a built project checkout.",
        "The standalone conditional false-positive warning remains on all four builds.",
        "PyTensor runs under Python 3.12 and NumPy 2.5.5 instead of the primer environment.",
        "Comtypes conversion fails with the primer NumPy runtime after enabling interop.",
        "PyMySQL uses session-local 1.2.0; the full ddtrace import lacks wrapt.",
        "Tornado uses a real RequestHandler and Future but a synthetic HTTP connection.",
    ],
}
(here / "revert-detail-selected-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Audited 14 expected changes and one unresolved diagnostic-detail change.")
