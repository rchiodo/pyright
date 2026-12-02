import copy
from collections import Counter
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
OTHER = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
ROOT = Path(r"Q:\src\primer-cmp")
RECORDS = json.loads((HERE / "verification.json").read_text(encoding="utf-8"))
IDS = [19, 175, 327, 328, 329, 608, 609, 673, 1564, 1567, 1568, 1570, 2727, 3021, 3031, 3399, 3437, 3438]


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key(diagnostic):
    return json.dumps(
        {field: diagnostic[field] for field in ("file", "severity", "message", "rule", "range") if field in diagnostic},
        sort_keys=True, ensure_ascii=False,
    )


def target(output, identifier):
    record = RECORDS[identifier]
    return [
        diagnostic for diagnostic in output["generalDiagnostics"]
        if diagnostic["file"].replace("\\", "/").casefold().endswith("/" + record["file"].casefold())
        and diagnostic["range"]["start"]["line"] + 1 == record["line"]
        and diagnostic["range"]["start"]["character"] + 1 == record["col"]
    ]


def exact(output, identifier, expected):
    matches = target(output, identifier)
    record = RECORDS[identifier]
    old = sum(diagnostic["message"] == record["old"] for diagnostic in matches if record["old"] is not None)
    new = sum(diagnostic["message"] == record["new"] for diagnostic in matches if record["new"] is not None)
    assert (old, new) == expected, (identifier, old, new, matches)
    return {"old": old, "new": new, "total_same_span": len(matches)}


result = {
    "ids": IDS,
    "records": {str(identifier): {
        field: RECORDS[identifier][field] for field in ("proj", "file", "line", "col", "kind", "attr", "attribution")
    } for identifier in IDS},
    "overlays": {},
    "full_snapshots": {},
    "runtime": {},
    "controls": {},
}
overlay_names = {
    "sympy": "sympy-roots-conditions-tensor-overlay-replay.json",
    "pytensor": "pytensor-scan-output-overlay-replay.json",
    "jax": "jax-shape-constraints-overlay-replay.json",
    "sklearn": "sklearn-prediction-messages-overlay-replay.json",
    "xarray": "xarray-unstack-replace-overlay-replay.json",
}
for group, name in overlay_names.items():
    summary = load(OTHER / name)
    paths = summary.get("sources", {"source": summary.get("source")})
    hashes = summary["source_sha256"]
    if isinstance(hashes, str):
        hashes = {"source": hashes}
    for label, path in paths.items():
        assert sha(path) == hashes[label], (group, label)
    result["overlays"][group] = {}
    for revision, build in summary["builds"].items():
        original = load(build["original"])
        observed = load(build["output"])
        assert original["summary"]["filesAnalyzed"] == observed["summary"]["filesAnalyzed"]

        def normalized(diagnostic):
            item = copy.deepcopy(diagnostic)
            if group == "sklearn":
                name = item["file"].casefold()
                if name == paths["mlp"].casefold():
                    start, count = 660, 2
                elif name == paths["svm"].casefold():
                    start, count = 1203, 1
                else:
                    return item
                line = item["range"]["start"]["line"]
                if start <= line < start + count:
                    return None
                for boundary in ("start", "end"):
                    if item["range"][boundary]["line"] >= start + count:
                        item["range"][boundary]["line"] -= count
            return item

        before = Counter(key(d) for d in original["generalDiagnostics"] if d["severity"] != "information")
        after = Counter(
            key(item) for diagnostic in observed["generalDiagnostics"]
            if (item := normalized(diagnostic)) is not None and item["severity"] != "information"
        )
        assert before == after, (group, revision, before - after, after - before)
        reported = build.get("reveals", build.get("controls", []))
        observed_keys = Counter(key(d) for d in observed["generalDiagnostics"])
        assert all(observed_keys[key(d)] for d in reported), (group, revision)
        result["overlays"][group][revision] = {
            "original": build["original"], "original_sha256": sha(build["original"]),
            "output": build["output"], "output_sha256": sha(build["output"]),
            "files": observed["summary"]["filesAnalyzed"],
            "ordinary_diagnostic_count": sum(before.values()),
            "ordinary_multiset_matches": True, "reveals": reported,
        }

sympy_revisions = (
    "a28cce407", "e4967c79c", "a07bbdeae", "cd578624f", "bd343ad2a", "b57fefae2", "2981f9f1c",
)
for revision in sympy_revisions:
    path = HERE / "sympy-order-full-e4967c79c.json" if revision == "e4967c79c" else (
        ROOT / "full" / revision / "sympy.json"
    )
    output = load(path)
    assert output["summary"]["filesAnalyzed"] == 1568
    counts = {}
    for identifier in (1567, 1568, 1570, 3021, 3031, 3399):
        old = revision in ("a28cce407", "e4967c79c")
        if identifier in (3021, 3031, 3399):
            expected = (0, 0) if old else (0, 1)
        else:
            expected = (1, 0) if old else (0, 1)
        counts[str(identifier)] = exact(output, identifier, expected)
    counts["1564"] = exact(output, 1564, (1, 0) if revision in sympy_revisions[:4] else (0, 1))
    expected_2727 = (1, 0) if revision in sympy_revisions[:2] else (
        (0, 1) if revision in sympy_revisions[-2:] else (0, 0)
    )
    counts["2727"] = exact(output, 2727, expected_2727)
    if expected_2727 == (0, 0):
        messages = target(output, 2727)
        assert len(messages) == 1
        assert "Self@Product" in messages[0]["message"] and "Product*" in messages[0]["message"]
        assert messages[0]["message"] != RECORDS[2727]["old"]
    result["full_snapshots"][revision] = {"path": str(path), "sha256": sha(path), "targets": counts}

for revision in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    path = ROOT / "full" / revision / "scikit-learn.json"
    output = load(path)
    assert output["summary"]["filesAnalyzed"] == 1036
    for identifier in (608, 609, 673):
        exact(output, identifier, (1, 0) if revision in ("a28cce407", "bd343ad2a") else (0, 1))
    result["full_snapshots"][revision]["sklearn_path"] = str(path)
    result["full_snapshots"][revision]["sklearn_sha256"] = sha(path)

pip_parent = load(HERE / "pip-profiling-regex-parent.json")
assert pip_parent["exit_code"] == 1 and not pip_parent["stderr"]
assert pip_parent["output"]["summary"]["filesAnalyzed"] == 10
exact(pip_parent["output"], 19, (1, 0))
for revision in ("a28cce407", "a07bbdeae", "2981f9f1c"):
    output = load(ROOT / "sweep" / revision / "pip.json")
    assert output["summary"]["filesAnalyzed"] == 10
    exact(output, 19, (1, 0) if revision == "a28cce407" else (0, 1))
result["pip_exact_parent"] = str(HERE / "pip-profiling-regex-parent.json")

for revision in ("a28cce407", "361c8ffc3", "e4967c79c", "a07bbdeae", "2981f9f1c"):
    build = load(OTHER / overlay_names["pytensor"])["builds"][revision]
    output = load(build["original"])
    for identifier in (3437, 3438):
        exact(output, identifier, (1, 0) if revision == "a28cce407" else (
            (0, 1) if revision in ("a07bbdeae", "2981f9f1c") else (0, 0)
        ))

jax = load(OTHER / overlay_names["jax"])
for revision in ("a28cce407", "2981f9f1c"):
    output = load(jax["builds"][revision]["original"])
    for identifier in (327, 328, 329):
        exact(output, identifier, (0, 0) if revision == "a28cce407" else (0, 1))
        assert len(target(output, identifier)) == 1

for group in (
    "sympy-roots-conditions-tensor", "pip-profiling-regex", "pytensor-scan-output",
    "jax-shape-constraints", "sklearn-prediction-messages", "xarray-unstack-replace",
):
    reference = load(OTHER / f"{group}-runtime.json")
    independent = load(HERE / f"{group}-runtime.json")
    source_hashes = independent["source_sha256"]
    if isinstance(source_hashes, str):
        source_hashes = {str(ROOT / r"base\projects\pip\src\pip\_vendor\pygments\lexer.py"): source_hashes}
    for source, digest in source_hashes.items():
        assert sha(source) == digest
    for field in ("events", "normal_tokens", "profiled_tokens", "direct_matcher_controls"):
        if field in reference:
            assert reference[field] == independent[field], (group, field)
    result["runtime"][group] = {
        "path": str(HERE / f"{group}-runtime.json"),
        "sha256": sha(HERE / f"{group}-runtime.json"),
        "limitations": independent.get("limitations", []),
    }

independent_controls = load(HERE / "released-static-controls-independent.json")
for group in ("sympy-roots-conditions-tensor", "pip-profiling-regex"):
    reference = load(OTHER / f"{group}-controls-replay.json")
    for revision, independent in independent_controls[group].items():
        assert independent["output"]["generalDiagnostics"] == (
            reference["results"][revision]["output"]["generalDiagnostics"]
        )
    result["controls"][group] = list(independent_controls[group])

strict = load(HERE / "sklearn-prediction-unknown-overlay.json")
for revision, build in strict.items():
    errors = [d for d in build["controls"] if d.get("rule") == "reportUnknownVariableType"]
    reveals = [d for d in build["controls"] if d["severity"] == "information"]
    assert len(errors) == len(reveals) == 3
    assert all("partially unknown" in d["message"] for d in errors)
    suffix = "dtype[Unknown]" if revision == "bd343ad2a" else "dtype[Any]"
    assert all(suffix in d["message"] for d in reveals)
result["controls"]["sklearn_strict_unknown"] = {
    "path": str(HERE / "sklearn-prediction-unknown-overlay.json"),
    "overlay_sha256": sha(HERE / "sklearn_prediction_unknown_overlay.js"),
    "unknown_diagnostics_retained": True,
}

xarray = load(OTHER / overlay_names["xarray"])
assert "dtype[Any]" in RECORDS[175]["old"] and RECORDS[175]["new"] is None
for revision, build in xarray["builds"].items():
    parent = revision in ("a28cce407", "bd343ad2a")
    data_reveal = next(d["message"] for d in build["reveals"] if d["message"].startswith('Type of "data"'))
    assert ('ndarray[tuple[int], dtype[Unknown]] | Unknown' in data_reveal) == parent
    assert (data_reveal == 'Type of "data" is "Unknown"') == (not parent)
    assert any("data: int" in d["message"] for d in build["reveals"])
    data_errors = [d for d in build["original_call_diagnostics"] if d["range"]["start"]["character"] + 1 == 73]
    dims_errors = [d for d in build["original_call_diagnostics"] if d["range"]["start"]["character"] + 1 == 58]
    assert len(data_errors) == int(parent) and len(dims_errors) == 1
    if parent:
        assert "dtype[Unknown]" in data_errors[0]["message"]

xarray_consumer = load(OTHER / "xarray-unstack-consumer-overlay-replay.json")
assert sha(xarray_consumer["source"]) == xarray_consumer["source_sha256"]
for revision, build in xarray_consumer["builds"].items():
    original = load(build["original"])
    observed = load(build["output"])
    controls = [
        d for d in observed["generalDiagnostics"]
        if d["file"].casefold() == xarray_consumer["source"].casefold()
        and d["range"]["start"]["line"] + 1 == 1885
        and "__copilot_missing_unstack_method__" in d["message"]
    ]
    assert controls == build["control_diagnostics"]
    assert len(controls) == int(revision == "bd343ad2a")
    if controls:
        assert controls[0]["rule"] == "reportAttributeAccessIssue"
    assert Counter(map(key, original["generalDiagnostics"])) == Counter(
        key(d) for d in observed["generalDiagnostics"] if d not in controls
    )
result["controls"]["xarray_injected_consumer"] = {
    "path": str(OTHER / "xarray-unstack-consumer-overlay-replay.json"),
    "parent_errors": 1, "candidate_errors": 0,
    "source_sha256": xarray_consumer["source_sha256"],
}
minimal_xarray = load(HERE / "xarray-unstack-minimal-runtime.json")
assert minimal_xarray["observations"] and all(
    item["type"] == "ndarray" and item["error"] for item in minimal_xarray["observations"]
)
result["controls"]["xarray_minimal_runtime"] = str(HERE / "xarray-unstack-minimal-runtime.json")

minimal = load(HERE / "sympy-condition-set-minimal-replay.json")
for revision, build in minimal.items():
    errors = build["output"]["generalDiagnostics"]
    assert len([d for d in errors if d["file"].casefold().endswith("sympy_condition_set_minimal.py")]) == 2
    actual = [d for d in errors if d["file"].casefold().endswith("conditionset.py")
              and d["range"]["start"]["line"] + 1 == 167]
    assert sum(d["message"] == RECORDS[3031]["new"] for d in actual) == int(
        revision in ("a07bbdeae", "2981f9f1c")
    )
    assert any("Basic" in d["message"] for d in actual)
assert load(HERE / "sympy-condition-set-minimal-runtime.json")["site_events"]
result["controls"]["conditionset_minimal"] = str(HERE / "sympy-condition-set-minimal-replay.json")

product_runtime = load(HERE / "sympy-product-messages-runtime.json")
assert product_runtime["pytest_exit_code"] == 0
for source, digest in product_runtime["source_sha256"].items():
    assert sha(source) == digest
assert set(product_runtime["invalid_controls"]) == {
    "expr_times_basic", "expr_times_tuple", "basic_times_tuple", "tuple_times_tuple",
}
for build in load(HERE / "sympy-product-messages-controls-replay.json").values():
    diagnostics = build["output"]["generalDiagnostics"]
    assert [d["range"]["start"]["line"] + 1 for d in diagnostics if d["severity"] == "error"] == [6, 7, 8, 9]
    assert any('Type of "custom.doit()"' in d["message"] and "CustomProduct" in d["message"] for d in diagnostics)
result["controls"]["product"] = {
    "runtime": str(HERE / "sympy-product-messages-runtime.json"),
    "static": str(HERE / "sympy-product-messages-controls-replay.json"),
}
result["limitations"] = [
    "Cached full-project and coordinator overlay outputs were independently compared, not rerun.",
    "JAX release 19-file message differs from the original primer baseline; main matches.",
    "Xarray's 16-file baseline reports dtype[Unknown], while the original primer reports dtype[Any].",
    "Runtime observations and strict-mode checks cover only their documented selected paths and fixtures.",
    "Product ID 1564 changes conditional versus synthesized self types within a bounded snapshot interval.",
]
(HERE / "released-batch-independent-audit.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Independently checked released overlay multisets, source hashes, target snapshots and controls.")
