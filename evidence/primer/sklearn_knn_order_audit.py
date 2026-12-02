import json
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
static = load("sklearn-knn-order-independent-replay.json")
runtime = load("sklearn-knn-order-independent-runtime.json")
original = load("sklearn-knn-mask-audit.json")
ids = [529, 748, 749, 751]
assert static["ids"] == ids
assert static["source_sha256"] == runtime["source_sha256"]["knn"] == original["source_sha256"]["knn"]
assert static["probe_sha256"] == runtime["typed_control_sha256"]
assert all(not static["marker_probes"][revision]["result"]["generalDiagnostics"]
           for revision in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"))
assert all(static["overlays"][revision]["ordinary_matches_cached"]
           and static["overlays"][revision]["matches_coordinator"]
           for revision in ("bd343ad2a", "b57fefae2"))
assert static["guard"]["removed_count"] == 6 and static["guard"]["added_count"] == 1
assert static["primer_text"]["release"]["new_bool_errors"] == 0
assert static["primer_text"]["main"]["new_bool_errors"] == 4
assert all(static["primer_text"][revision]["retained_340_argument_error"] == 1
           for revision in ("release", "main"))
assert runtime["matches_coordinator"]
assert [runtime["outcomes"][name]["line"] for name in (
    "scalar_transform_mask", "scalar_fit_mask", "scalar_fit_mask_with_repaired_private_state"
)] == [288, 315, 324]
assert original["normal_line_visits"] == {"288": 24, "302": 24, "319": 66, "340": 12, "359": 28}
assert set(runtime["logical_not_scalar_indexing"]) == {"False", "True"}
result = {
    "ids": ids,
    "category": "verified-expected",
    "qualification": (
        "The new builtins.bool alternative is a real invalid mask for a statically accepted unusual float "
        "subclass, so these are locally correct conservative index checks. Ordinary tested masks are ndarrays, "
        "and the later reported indexing operations are preceded by another failing operation for the witnessed "
        "builtins-bool paths. They are redundant at runtime in that scope, not four independently reached bugs."
    ),
    "exact_parent_change_68_file_multisets_preserved": True,
    "independent_four_build_marker_controls_accepted": True,
    "candidate_mask_reveals_add_builtin_bool": True,
    "guard_removes_five_bool_errors_but_changes_another_explanation": True,
    "original_675_file_endpoint_outputs_verified": True,
    "record_529_old_argument_warning_persists_as_record_750": True,
    "first_line_change_for_four_records": {"added": 4, "removed": 1},
    "ordinary_test_case_visits": original["normal_line_visits"],
    "constructed_failure_lines": [288, 315, 324],
    "runtime_and_fixture_limitations": runtime["limitations"],
    "evidence": [
        "sklearn-knn-order-independent-replay.json",
        "sklearn-knn-order-independent-runtime.json",
        "sklearn-knn-mask-audit.json",
    ],
}
(here / "sklearn-knn-order-independent-audit.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Independently audited KNN IDs", ids)
