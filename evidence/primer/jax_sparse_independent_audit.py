import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
coordinator_audit = json.loads((other / "jax-sparse-audit.json").read_text(encoding="utf-8"))
coordinator_static = json.loads((other / "jax-sparse-static.json").read_text(encoding="utf-8"))
coordinator_runtime = json.loads((other / "jax-sparse-runtime.json").read_text(encoding="utf-8"))
static = load("jax-sparse-independent-static.json")
runtime = load("jax-sparse-runtime.json")
records = {item["id"]: item for item in load("attributed.json") if item["id"] in range(354, 360)}
assert set(records) == set(coordinator_audit["ids"]) == set(range(354, 360))
assert all(coordinator_audit["checks"].values())
assert runtime == coordinator_runtime
assert all(
    all(kind["matches_coordinator_complete_multiset"] for kind in version.values())
    for version in static["versions"].values()
)
assert all(v["cached_full_multiset_equal"] and v["overlay_ordinary_equal"]
           for v in coordinator_static["builds"].values())
before = Counter(map(tuple, static["versions"]["bd343ad2a"]["original"]["diagnostics"]))
after = Counter(map(tuple, static["versions"]["b57fefae2"]["original"]["diagnostics"]))
removed, added = before - after, after - before
assert sum(removed.values()) == sum(added.values()) == 6
for side, changes in (("old", removed), ("new", added)):
    for identifier, record in records.items():
        hits = [
            item for item, count in changes.items() if count == 1
            and item[0].endswith(record["file"].replace("/", "\\").lower())
            and item[1:3] == (record["line"], record["col"])
            and item[5] == record[side + "_sev"]
            and item[6] == record[side + "_rule"]
            and item[7] == record[side].replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == 1, (identifier, side)

assert len(runtime["original_tests"]) == 10
assert all(test["result"] == "passed" for test in runtime["original_tests"])
assert all(runtime["target_line_hits"].values())
assert len(runtime["flag_results"]) == 24
for entry in runtime["flag_results"]:
    assert entry["output_length"] == (
        1 + entry["return_index"] + entry["return_inverse"] + entry["return_true_size"]
    )
assert runtime["scalar_nse_type"] == "int"
assert runtime["direct_extract_sum_jvp_dot"] == runtime["high_level_jvp"] == "passed"
wrapped = {v["count"]: v for v in runtime["wrapped_observations"]}
assert set(wrapped) == {0, 1}
assert wrapped[1]["wrapped_provides_original"]
assert wrapped[1]["wrapped_signature"] == "(*args)"
assert wrapped[1]["original_signature"] == "(out_array, lhs_data, lhs_indices, rhs)"
assert "unexpected keyword argument 'out_array'" in wrapped[1]["keywords_error"]
for identifier in (354, 357, 359):
    assert '"Literal[1]" is not iterable' in records[identifier]["old"]
    assert '"int" is not iterable' in records[identifier]["new"]
for identifier in (356, 358):
    assert '"Unknown | Array |' in records[identifier]["old"]
    assert '"Array | tuple[' in records[identifier]["new"]
    assert "Tuple size mismatch; expected 3 but received 2" in records[identifier]["new"]

audit = {
    "ids": list(range(354, 360)),
    "expected_ids": [354, 355, 357, 359],
    "undetermined_ids": [356, 358],
    "all_original_overlay_probe_multisets_match_coordinator": True,
    "independent_runtime_matches_coordinator": True,
    "all_originals_match_sweeps_and_overlays_preserve_diagnostics": True,
    "parent_commit_delta_exactly_six_message_replacements": True,
    "unchanged_tests_run_traced_and_untraced": 10,
    "flag_cases": 24,
    "int_scalar_is_observed_as_tuple_element_not_top_level_result": True,
    "wrapped_keyword_warning_is_retained_and_has_constructed_runtime_witness": True,
    "unknown_removal_general_soundness_not_established": True,
    "limitations": coordinator_audit["runtime_limitations"],
}
(here / "jax-sparse-independent-audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
print("Independently reconciled six JAX sparse records.")
