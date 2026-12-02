import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda path: json.loads(path.read_text(encoding="utf-8"))
static = load(here / "pandas-quantile-independent-static.json")
runtime = load(here / "pandas-quantile-independent-runtime.json")
coordinator = load(other / "pandas-stubs-quantile-static.json")
audit = load(other / "pandas-stubs-quantile-audit.json")
ledger = {item["id"]: item for item in load(here / "verification.pre-pandas-datetime.json")}
assert audit["ids"] == [1412] and all(audit["checks"].values())
versions = static["versions"]
parent = Counter(map(tuple, versions["e4967c79c"]["original"]))
commit = Counter(map(tuple, versions["a07bbdeae"]["original"]))
removed, added = parent - commit, commit - parent
assert sum(removed.values()) == 2 and not added
for ident in (1412, 1413):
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
    assert all(data[k]["matches_coordinator_complete_multiset"] for k in ("overlay", "witness"))
    cached = coordinator["builds"][sha]["original_cached"]
    assert cached is None if sha == "e4967c79c" else cached["full_multiset_equal"]
    original = Counter(tuple(d) for d in data["original"] if d[5] != "information")
    overlay = Counter(tuple(d) for d in data["overlay"]["diagnostics"] if d[5] != "information")
    assert original == overlay
    infos = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    assert 'Type of "a" is "Series[Any]"' in infos
    inferred = "Any" if old else "floating[Any]"
    assert f'Type of "a.quantile(interpolation="nearest")" is "{inferred}"' in infos
    assert 'Type of "a.quantile(interpolation="linear")" is "floating[Any]"' in infos
    witness = data["witness"]["diagnostics"]
    at = lambda line, rule: [d for d in witness if d[1] == line and d[6] == rule]
    assert len(at(13, "reportAssertTypeFailure")) == int(old)
    assert len(at(18, "reportUnnecessaryIsInstance")) == int(not old)
    assert len(at(28, "reportAssignmentType")) == int(not old)
    for expr, output in (
        ('integers.quantile(interpolation="nearest")', "integer[Any]"),
        ('floats.quantile(interpolation="nearest")', "floating[Any]"),
        ('integers.quantile(interpolation="linear")', "floating[Any]"),
    ):
        assert any(d[7] == f'Type of "{expr}" is "{output}"' for d in witness)
    minimal = data["minimal"]["diagnostics"]
    assert sum(d[1] == 12 and d[6] == "reportAssertTypeFailure" for d in minimal) == int(old)
    assert any(d[1] == 11 and d[7] == f'Type of "result" is "{inferred}"' for d in minimal)

assert runtime["original_test_passed_with_real_and_recording_check"]
assert runtime["matrix_original_and_failure_match_coordinator"]
assert len(runtime["cases"]) == 10 and runtime["check_calls"] == 15
assert runtime["integer_ratio_failure"]["exception"] == "AttributeError"
assert "AttributeError" in runtime["minimal_stdout"]
result = {
    "ids": [1412], "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "original_overlay_witness_complete_multisets_match_coordinator_all_builds": True,
        "three_cached_sweeps_match_and_parent_has_no_cached_sweep": True,
        "parent_commit_file_delta_target_and_separate_1413": True,
        "original_overlays_preserve_non_information_diagnostics": True,
        "record_identity_fields_match_parent_removal": True,
        "typed_integer_float_and_linear_controls_confirmed": True,
        "original_test_and_dtype_interpolation_matrix_replayed": True,
        "minimal_quantile_runtime_failure_replayed": True,
    },
    "static": "pandas-quantile-independent-static.json",
    "runtime": "pandas-quantile-independent-runtime.json",
    "minimal": "pandas_quantile_minimal.py",
    "typing_spec": "https://typing.python.org/en/latest/spec/overload.html#overload-call-evaluation",
    "classification": "verified-regression",
    "qualification": (
        "The original float result really is floating. Old Any already accepted the invalid float-only "
        "method; only the exact-type assertion mismatch is newly lost. The integer frame and consumer "
        "are constructed controls. Runtime pandas 3.1.1 differs from the project's 3.1.0 pin."
    ),
}
(here / "pandas-quantile-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Independently audited quantile identity and four-build controls.")
