import hashlib
import json
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
data = {name: load(f"spark-{name}-independent-static.json")
        for name in ("where", "timer", "tuple", "regex", "misuse")}
runtime = load("spark-released-independent-runtime.json")
minimal = load("spark-where-timer-minimal-replay.json")
ledger = {r["id"]: r for r in load("verification.json")}
assert {name: set(item["ids"]) for name, item in data.items()} == {
    "where": {3551}, "timer": {3556}, "tuple": {3486, 3487},
    "regex": {3488, 3489, 3490}, "misuse": set(),
}
assert hashlib.sha256(Path(minimal["source"]).read_bytes()).hexdigest() == minimal["source_sha256"]
for name, group in data.items():
    assert hashlib.sha256(Path(group["source"]).read_bytes()).hexdigest() == group["source_sha256"]
    assert runtime["source_sha256"][group["source"]] == group["source_sha256"]
    assert hashlib.sha256(Path(group["overlay"]).read_bytes()).hexdigest() == group["overlay_sha256"]
    for run in group["runs"].values():
        assert run["matches_handoff"] and run["overlay_preserves_diagnostics"]
        assert run["cached_missing"] == 0
        assert run["cached_extra"] == (10 if name == "misuse" else 0)
    if group["ids"]:
        assert group["parent_to_change_exactly_ids"]

for sha, run in data["where"]["runs"].items():
    inferred = "Any" if sha in ("a28cce407", "7104312c0") else "Series[Any]"
    assert run["reveals"] == ['Type of "pdf.a" is "Series[Any]"',
                              f'Type of "pdf.a + 10" is "{inferred}"']
for sha, run in data["timer"]["runs"].items():
    inferred = "Any" if sha in ("a28cce407", "7104312c0") else "Series[Any] | Any"
    assert run["reveals"] == ['Type of "row" is "DataFrame | Row"',
                              'Type of "event_time_ms" is "Series[Any] | Any"',
                              f'Type of "event_time_ms + 5000" is "{inferred}"']
for run in data["misuse"]["runs"].values():
    assert run["reveals"] == ['Type of "tester" is "TwsTester"',
                              'Type of "tester.testInPandas" is "(key: Any, input: DataFrame) -> DataFrame"']
for ident in (3486, 3487):
    old, new = ledger[ident]["old"], ledger[ident]["new"]
    assert old.replace("tuple[tuple[str, str], tuple[str, str]]",
                       "tuple[tuple[Literal['c'], Literal['z']], tuple[Literal['d'], Literal['w']]]") == new
for ident, pattern in ((3488, "^.oo$"), (3489, "^.ooo$"), (3490, "^.oo$")):
    record = ledger[ident]
    assert f"Literal['{pattern}']" in record["new"]
    assert 'in function "replace"]' in record["old"]
    assert 'in function "replace"]' not in record["new"]
assert runtime["where_result"] == runtime["where_expected"] and runtime["invalid_where"] == "ValueError"
assert runtime["timer_original_test"] == "passed"
assert runtime["timer_original_events"] == [{"pandas": False, "row": "Row", "event": "int", "expiry": "int"}] * 2
assert runtime["timer_mismatched_event"] == [{"pandas": False, "row": "DataFrame",
                                               "event": "Series", "expiry": "Series"}]
assert "truth value of a Series is ambiguous" in runtime["timer_mismatched_error"]
assert runtime["pandas_intersection"] == [["c", "z"]]
assert runtime["spark_intersection_conversion"] == [[["c", "z"], ["d", "w"]]]
assert runtime["pandas_regex"] == {"163": ["bat", "new", "bait", "abc", "bar", "new"],
                                   "167": ["bato", "new", "baito", "abco", "baro", "new"]}
assert runtime["spark_regex_validation"]["163"]["status"] == "boundary"
assert runtime["spark_regex_validation"]["166"]["status"] == "boundary"
assert runtime["spark_regex_validation"]["178"]["status"] == "ValueError"
for sha, run in minimal["builds"].items():
    errors = [(d["range"]["start"]["line"] + 1, d.get("rule"))
              for d in run["diagnostics"] if d["severity"] == "error"]
    assert errors == ([(13, "reportArgumentType")] if sha in ("a28cce407", "7104312c0")
                      else [(12, "reportArgumentType"), (13, "reportArgumentType"),
                            (20, "reportArgumentType"), (28, "reportArgumentType")])

result = {
    "expected_ids": [3486, 3487, 3488, 3489, 3490],
    "bounded_compatibility_regression_ids": [3551, 3556],
    "checks": {
        "four_exact_revision_multisets_match_sweeps_for_each_target_file": True,
        "parent_to_commit_deltas_equal_targets": True,
        "all_overlays_preserve_existing_diagnostics": True,
        "misuse_overlay_preserves_selected_file_diagnostics_despite_ten_cached_extras": True,
        "minimal_where_and_timer_examples_compare_inference_and_controls": True,
        "pandas_where_and_original_timer_test_execute": True,
        "mismatched_timer_mode_fails_in_actual_tester": True,
        "tuple_and_regex_original_operations_or_bounded_pre_jvm_paths_execute": True,
        "literal_and_dollar_message_substitutions_checked": True,
    },
    "qualifications": [
        "3551 is a pandas-stub compatibility false positive; the annotation omits Series in other.",
        "3556 is a bounded normal row-mode compatibility warning; the declared input union also covers "
        "a genuinely failing constructed mode mismatch, so the warning follows the declared contract.",
        "The timer mode misuse is statically accepted, but violates Spark's documented mode pairing.",
        "Tuple warnings already existed and the diagnostics become more precise; one Series regex call "
        "has conflicting arguments and intentionally raises at runtime.",
        "No full pandas-on-Spark/distributed execution or JVM is established.",
        "Runtime Python 3.12.13, pandas 2.3.3, NumPy 2.5.5 and Arrow 18.1.0; static primer Python 3.11.",
    ],
    "minimal": "spark-where-timer-minimal-replay.json",
    "runtime": "spark-released-independent-runtime.json",
}
(here / "spark-released-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Audited five Spark message refinements and two bounded compatibility diagnostics.")
