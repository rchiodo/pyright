import hashlib
import json
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
static = load("spark-datetime-arithmetic-static.json")
runtime = load("spark-datetime-arithmetic-runtime.json")
minimal = load("spark-datetime-arithmetic-minimal-replay.json")
ledger = {item["id"]: item for item in load("verification.json")}
ids = {3552, 3553, 3554, 3555}
assert set(static["versions"]) == set(minimal["builds"]) == {
    "a28cce407", "e4967c79c", "a07bbdeae", "2981f9f1c"
}
assert static["revision"] == "0bcfe02d3cad22a9fd4c22a48cf0ae346498dffe" and not static["status"]
for path, digest in static["hashes"].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
assert runtime["source_sha256"] == static["hashes"][runtime["source"]]
assert hashlib.sha256(Path(minimal["source"]).read_bytes()).hexdigest() == minimal["source_sha256"]
parent = Counter(map(tuple, static["versions"]["e4967c79c"]["original"]["diagnostics"]))
commit = Counter(map(tuple, static["versions"]["a07bbdeae"]["original"]["diagnostics"]))
removed, added = parent - commit, commit - parent
assert not removed and sum(added.values()) == 6
assert {item[1] for item in added} == {56, 66, 133, 138, 143, 168}
for ident in ids:
    record = ledger[ident]
    assert (record["proj"], record["kind"], record["attr"], record["attribution"], record["category"]) == (
        "spark", "added", "a07bbdeae", "exact", "unverified"
    )
    target = [
        item for item, count in added.items()
        if count == 1 and item[0].endswith(record["file"].replace("/", "\\").lower())
        and item[1:3] == (record["line"], record["col"]) and item[5] == "error"
        and item[6] == "reportOperatorIssue" and item[7] == record["new"]
    ]
    assert len(target) == 1, (ident, target)
    for sha, data in static["versions"].items():
        matching = [item for item in data["original"]["diagnostics"] if tuple(item) == target[0]]
        assert len(matching) == (sha in ("a07bbdeae", "2981f9f1c")), (ident, sha)

for sha, data in static["versions"].items():
    assert data["cache"]["complete_multiset_equal"] and data["cache"]["files_analyzed"] == 25
    assert data["overlay_ordinary_equal"]
    probe = data["probe"]["diagnostics"]
    at = lambda line, rule: [d for d in probe if d[1] == line and d[6] == rule]
    assert not any(d[5] == "error" and d[1] in (31, 32, 33, 34, 35, 38) for d in probe)
    assert any(d[7] == 'Type of "gradual._proto_floordiv(seconds)" is "ElementOpsMixin[int]"' for d in probe)
    assert any(d[7] == 'Type of "duration // seconds" is "Series[int]"' for d in probe)
    assert bool(at(36, "reportOperatorIssue")) == (sha != "e4967c79c")
    assert bool(at(37, "reportCallIssue")) == (sha != "e4967c79c")
    assert all(at(line, "reportOperatorIssue") for line in (16, 17, 18, 22))
    overlay_info = {d[7] for d in data["overlay"]["diagnostics"] if d[5] == "information"}
    inferred = "Series[date]" if sha in ("a07bbdeae", "2981f9f1c") else "Any"
    assert f'Type of "pdf["end_date"].dt.date" is "{inferred}"' in overlay_info
    assert f'Type of "pdf["start_date"].dt.date" is "{inferred}"' in overlay_info
    input_type = "Any" if sha == "a28cce407" else "Series[Any]"
    assert f'Type of "pd.Timestamp("2013-3-11 21:45:00") - pdf["start_date"]" is "{input_type}"' in overlay_info

assert (runtime["pandas"], runtime["numpy"]) == ("2.2.3", "1.26.4")
actual = {x["line"]: x for x in runtime["observations"] if "line" in x}
assert set(actual) == {66, 133, 138, 143}
assert all(x["type"] == "Series" and x["dtype"] == "int64" and len(x["values"]) == 3 for x in actual.values())
controls = {x["control"]: x for x in runtime["observations"] if "control" in x}
assert set(controls) == {"integer_floor_divide_timedelta", "date_series_minus_integer"}
assert all(x["exception"] == "TypeError" for x in controls.values())
for sha, run in minimal["builds"].items():
    errors = {(d["range"]["start"]["line"] + 1, d.get("rule"))
              for d in run["diagnostics"] if d["severity"] == "error"}
    expected = {(11, "reportOperatorIssue")} if sha != "e4967c79c" else set()
    if sha in ("a07bbdeae", "2981f9f1c"):
        expected |= {(line, "reportOperatorIssue") for line in (18, 19, 20)}
    assert errors == expected

result = {
    "ids": sorted(ids), "parent": "e4967c79c", "commit": "a07bbdeae",
    "checks": {
        "target_full_messages_ranges_rules_and_severities_match_all_four_25_file_sweeps": True,
        "original_overlays_preserve_all_ordinary_diagnostics": True,
        "parent_commit_file_delta_has_six_additions_including_four_targets": True,
        "gradual_series_assignable_to_typed_series_and_protocol_in_all_builds": True,
        "gradual_operator_and_explicit_method_rejected_except_exact_parent": True,
        "typed_timedelta_operator_and_gradual_protocol_method_accepted_all_builds": True,
        "date_series_operations_rejected_under_stubs_all_builds": True,
        "minimal_endpoint_reproductions_checked": True,
        "four_original_pandas_expressions_and_two_invalid_controls_executed": True,
    },
    "recommendations": {
        "3552": "verified-regression, false positive on the original reachable pandas operand",
        "3553": "verified-regression, bounded real-project false positive caused by incomplete pandas stubs",
        "3554": "verified-regression, bounded real-project false positive caused by incomplete pandas stubs",
        "3555": "verified-regression, bounded real-project false positive caused by incomplete pandas stubs",
    },
    "qualifications": [
        "The direct gradual Series floor-division witness also fails on release; the original release source "
        "does not warn because its intermediate is Any. Exact parent e4967c79c accepts it, and the intentional "
        "revert restores the direct false positive.",
        "The date-Series subtraction diagnostics follow the installed pandas-stubs declarations and are not "
        "asserted to be Pyright errors relative to those incomplete declarations.",
        "The original timestamp test is skipped by unittest. The extracted pandas expressions and pdf1 fixture "
        "were executed, not the full Spark test or a JVM.",
        "Runtime used Python 3.10.20, pandas 2.2.3 and NumPy 1.26.4. The Python 3.11 primer venv has "
        "pandas-stubs and NumPy 2.4.6 but no pandas runtime.",
    ],
    "static": "spark-datetime-arithmetic-static.json",
    "minimal": "spark-datetime-arithmetic-minimal-replay.json",
    "runtime": "spark-datetime-arithmetic-runtime.json",
}
(here / "spark-datetime-arithmetic-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Audited four Spark datetime records, minimal witnesses and original pandas expressions.")
