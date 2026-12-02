import hashlib
import json
from collections import Counter
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
static = load("spark-pandas-udf-independent-static.json")
runtime = load("spark-pandas-udf-independent-runtime.json")
minimal = load("spark-pandas-udf-minimal-replay.json")
ledger = {r["id"]: r for r in load("verification.json")}
versions = ("a28cce407", "7104312c0", "361c8ffc3", "2981f9f1c")
assert set(static["runs"]) == set(minimal["builds"]) == set(versions)
assert static["revision"] == "0bcfe02d3cad22a9fd4c22a48cf0ae346498dffe" and not static["status"]
assert hashlib.sha256(Path(static["source"]).read_bytes()).hexdigest() == static["source_sha256"]
assert hashlib.sha256(Path(static["overlay"]).read_bytes()).hexdigest() == static["overlay_sha256"]
assert hashlib.sha256(Path(minimal["source"]).read_bytes()).hexdigest() == minimal["source_sha256"]
assert runtime["source_sha256"] == static["source_sha256"]


def key(d):
    a, b = d["range"]["start"], d["range"]["end"]
    return (d["file"].replace("/", "\\").lower(), a["line"], a["character"], b["line"],
            b["character"], d["severity"], d.get("rule"), d["message"])


for sha in versions:
    data = static["runs"][sha]
    original = data["original"]["diagnostics"]
    cache = json.loads((Path(r"Q:\src\primer-cmp\sweep") / sha / "spark.json").read_text(
        encoding="utf-8-sig"))
    cached = [d for d in cache["generalDiagnostics"]
              if Path(d["file"]).resolve() == Path(static["source"]).resolve()]
    assert Counter(map(key, original)) == Counter(map(key, cached))
    assert data["matches_handoff_multiset"]
    expected_type = "Any" if sha in versions[:2] else "Series[Any]"
    assert data["reveals"] == [
        'Type of "plus_one_pandas" is "(s: Series[Any]) -> Series[Any]"',
        f'Type of "plus_one_pandas(pd.Series([1])) * 2" is "{expected_type}"',
    ]
    assert len(data["overlay_added_invalid_control"]) == 2
    before_errors = [d for d in original if d["range"]["start"]["line"] + 1 in (991, 996, 1001)]
    assert any(d["range"]["start"]["line"] + 1 == 991 and d.get("rule") == "reportCallIssue"
               for d in before_errors)
    assert any(d["range"]["start"]["line"] + 1 == 996 and d.get("rule") == "reportCallIssue"
               for d in before_errors)
    assert any(d["range"]["start"]["line"] + 1 == 1001 and d.get("rule") == "reportArgumentType"
               and d["message"].startswith('Argument of type "Column"')
               for d in before_errors)
    probe = minimal["builds"][sha]["diagnostics"]
    assert not any(d["range"]["start"]["line"] + 1 == 12 for d in probe)
    assert [(d["range"]["start"]["line"] + 1, d.get("rule")) for d in probe
            if d["range"]["start"]["line"] + 1 == 13] == [
        (13, "reportCallIssue"), (13, "reportArgumentType")
    ]
    at_changed = [d.get("rule") for d in probe if d["range"]["start"]["line"] + 1 == 14]
    assert at_changed == (["reportArgumentType"] if sha in versions[:2]
                          else ["reportCallIssue", "reportArgumentType", "reportArgumentType"])
    assert probe[-1]["message"] == f'Type of "plus_one(pd.Series([1])) * 2" is "{expected_type}"'

parent = Counter(map(key, static["runs"]["7104312c0"]["original"]["diagnostics"]))
changed = Counter(map(key, static["runs"]["361c8ffc3"]["original"]["diagnostics"]))
assert not (parent - changed) and sum((changed - parent).values()) == 2
for ident in (3558, 3559):
    record = ledger[ident]
    assert (record["proj"], record["kind"], record["attr"], record["attribution"]) == (
        "spark", "added", "361c8ffc3", "exact")
    assert sum(count for sig, count in (changed - parent).items()
               if sig[1:3] == (record["line"] - 1, record["col"] - 1) and sig[-1] == record["new"]) == 1
assert runtime["expression_result"] == runtime["transform_result"] == runtime["plain_column_callback"] == "Column"
assert runtime["invalid_series_callback"] == "HIGHER_ORDER_FUNCTION_SHOULD_RETURN_COLUMN"
assert [batch["multiplied"] for batch in runtime["batches"]] == [[4, 6, 8], [], [22, None]]
assert runtime["fake_java_udf_calls"] == 2
result = {
    "ids": [3558, 3559], "parent": "7104312c0", "commit": "361c8ffc3",
    "checks": {
        "four_full_original_file_diagnostic_multisets_match_cached_sweeps": True,
        "parent_to_commit_adds_only_two_target_diagnostics": True,
        "original_overlay_preserves_every_existing_diagnostic": True,
        "ordinary_column_callback_accepted_and_series_callback_rejected": True,
        "independently_run_minimal_repro_confirms_old_and_new_diagnostics": True,
        "existing_decorator_and_column_argument_errors_predate_change": True,
        "real_pyspark_wrapper_and_transform_python_boundary_execute_original_lambda": True,
        "pandas_callback_produces_expected_batches": True,
    },
    "recommendation": (
        "Two bounded compatibility false positives at one pandas_udf transform expression. "
        "The changed Series overload inference follows the annotated/stubbed signature, but the "
        "actual decorated Spark wrapper accepts and produces Columns at the tested Python boundary."
    ),
    "qualifications": [
        "The old version already warned at the decorator, the Column argument, and the unmultiplied "
        "analogous lambda; the result was not previously completely accepted.",
        "This does not establish a general Pyright or pandas Series typing defect.",
        "The SparkContext and JVM expression boundary were fake; the original distributed DataFrame test "
        "and Spark optimizer were not run.",
        "Runtime used Python 3.12.13, pandas 2.3.3, NumPy 2.5.5 and Arrow 18.1.0; static primer Python 3.11.",
    ],
    "static": "spark-pandas-udf-independent-static.json",
    "runtime": "spark-pandas-udf-independent-runtime.json",
    "minimal": "spark-pandas-udf-minimal-replay.json",
}
(here / "spark-pandas-udf-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Verified two Spark UDF diagnostics, minimal repro, and Python runtime controls.")
