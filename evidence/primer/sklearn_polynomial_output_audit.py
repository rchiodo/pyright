import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


records = {record["id"]: record for record in load("verification.json") if record["id"] in (638, 639, 640)}
assert set(records) == {638, 639, 640}
static = load("sklearn-polynomial-output-static.json")
runtime = load("sklearn-polynomial-output-runtime-expanded.json")
assert static["ids"] == [638, 639, 640] and static["scope"] == 68
source = Path(static["source"])
assert hashlib.sha256(source.read_bytes()).hexdigest() == static["source_sha256"]
assert runtime["sources"][str(source)] == static["source_sha256"]

consumer_errors = {}
for revision, expected in (("e4967c79c", "old"), ("a07bbdeae", "new")):
    build = static["builds"][revision]
    assert build["ordinary_matches_original"]
    assert build["original_only_count"] == build["overlay_only_count"] == 0
    raw = json.loads(Path(build["output"]).read_text(encoding="utf-8"))
    assert raw["summary"]["filesAnalyzed"] == 68
    for record in records.values():
        target = [
            d for d in raw["generalDiagnostics"]
            if d["file"].casefold() == str(source).casefold()
            and d.get("rule") == "reportArgumentType"
            and d["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
        ]
        assert len(target) == 1 and target[0]["message"] == record[expected]
    injected = build["injected"]
    assert len(injected) == 20
    consumer_errors[revision] = {}
    for line, expected_names in (
        (679, {"dense", "csr", "csc"}),
        (750, {"dense", "csr", "csc"}),
        (1400, {"csr", "csc"}),
    ):
        errors = [d for d in injected if d["range"]["start"]["line"] == line - 1 and d["severity"] == "error"]
        assert all(d.get("rule") == "reportArgumentType" for d in errors)
        actual = {
            name for name in ("dense", "csr", "csc")
            if any(f'"_review_{name}_int"' in error["message"] for error in errors)
        }
        assert actual == expected_names and len(errors) == len(expected_names)
        consumer_errors[revision][str(line)] = sorted(actual)
    for line in (679, 750):
        reveals = [d["message"] for d in injected if d["range"]["start"]["line"] == line - 1
                   and d["severity"] == "information"]
        assert len(reveals) == 4
        assert "ndarray[Unknown, Unknown]" in reveals[1]
        assert ("ndarray[tuple[int, int], dtype[Unknown]]" in reveals[1]) == (expected == "new")
        assert "csr_array[Unknown, Unknown]" in reveals[2]
        assert ("csr_array[Unknown, tuple[int, int]]" in reveals[2]) == (expected == "new")

assert runtime["completed_cases"] == {
    "test_polynomial_features_one_feature": 40,
    "test_polynomial_features_two_features": 100,
    "array_api": 32,
    "float32_fixture": 6,
}
original_dtypes = {
    str(line): sorted({event["dtype"] for event in runtime["events"]
                       if event["line"] == line and not event["case"].startswith("float32-fixture")})
    for line in (679, 750, 1400)
}
assert original_dtypes == {"679": ["float64"], "750": ["float64"], "1400": ["float32", "float64"]}
extra_returns = sorted({
    (event["type"], event["dtype"]) for event in runtime["transform_returns"]
    if event["case"].startswith("float32-fixture")
})
assert extra_returns == [("csc_array", "float32"), ("csr_array", "float32"), ("ndarray", "float32")]

audit = {
    "ids": [638, 639, 640],
    "verdict": "undetermined",
    "attribution": "e4967c79c -> a07bbdeae (#11739)",
    "parent_and_change_target_messages_match": True,
    "original_68_file_multisets_preserved_by_both_overlays": True,
    "integer_consumer_errors": consumer_errors,
    "original_runtime_output_dtypes": original_dtypes,
    "extra_float32_fixture_transform_return_types": extra_returns,
    "reason": (
        "The existing SparseABC argument error is unchanged apart from additional gradual dtype alternatives. "
        "Original extracted array-API tests witness float32 and float64 ndarray outputs; six non-original "
        "float32 fixture controls also exercise dense, CSR and CSC transform returns. Narrowed integer "
        "consumers have identical error locations on both builds, and gradual ndarray/CSR types were already "
        "present in the parent after isinstance narrowing. These controls do not establish that all new "
        "sparse alternatives are justified at the original assertion sites or that no other consumer "
        "loses useful precision."
    ),
    "limitations": runtime["limitations"] + [
        "No specific #11739 hunk or cache mechanism was identified.",
        "The tested consumer controls are not exhaustive and the original array-API test also supports non-NumPy namespaces.",
        "The 68-file sweep is not the 675-file original primer scope.",
    ],
    "evidence": [
        "sklearn_polynomial_output_static.py", "sklearn_polynomial_output_overlay.js",
        "sklearn-polynomial-output-static.json", "sklearn_polynomial_output_runtime.py",
        "sklearn-polynomial-output-runtime.json", "sklearn-polynomial-output-runtime-expanded.json",
    ],
}
(HERE / "sklearn-polynomial-output-audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
print("Polynomial audit passed:", audit["verdict"], audit["ids"])
