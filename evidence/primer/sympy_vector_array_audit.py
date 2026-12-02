from collections import Counter
import json
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
records = {r["id"]: r for r in load("attributed.json")}
ids = {2862, 2863, 2864, 3381, 3415, 3416, 3417}
replay = load("sympy-vector-array-replay.json")
counter = load("sympy-vector-array-counter-replay.json")
runtime = load("sympy-vector-array-runtime.json")
negative = load("sympy-vector-array-counter-runtime.json")
versions = replay["versions"]
expected_versions = {"a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"}
assert set(versions) == set(counter) == expected_versions


def signature(diagnostic):
    return (
        diagnostic["range"]["start"]["line"] + 1,
        diagnostic["range"]["start"]["character"] + 1,
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def record_signature(record, side):
    if record[side] is None:
        return None
    return (record["line"], record["col"], record[side + "_sev"], record[side + "_rule"],
            record[side].replace("\N{NO-BREAK SPACE}", " "))


assert all(records[i]["attr"] == "b57fefae2" for i in ids)
for sha, outputs in versions.items():
    old = sha in ("a28cce407", "bd343ad2a")
    for kind in ("vector", "array"):
        assert outputs[f"{kind}:original"]["matches_cached_file_multiset"]
        assert outputs[f"{kind}:overlay"]["preserves_original_diagnostics"]
        diagnostics = Counter(map(signature, outputs[f"{kind}:original"]["diagnostics"]))
        relevant = ids & ({3415, 3416, 3417} if kind == "vector" else {2862, 2863, 2864, 3381})
        for i in relevant:
            side = "old" if old else "new"
            target = record_signature(records[i], side)
            opposite = record_signature(records[i], "new" if old else "old")
            assert target is None or diagnostics[target] == 1, (sha, i, side)
            assert opposite is None or diagnostics[opposite] == 0, (sha, i, side)

for kind, relevant in (
    ("vector", {3415, 3416, 3417}),
    ("array", {2862, 2863, 2864, 3381}),
):
    old = Counter(map(signature, versions["bd343ad2a"][f"{kind}:original"]["diagnostics"]))
    new = Counter(map(signature, versions["b57fefae2"][f"{kind}:original"]["diagnostics"]))
    assert old - new == Counter(record_signature(records[i], "old") for i in relevant if records[i]["old"])
    assert new - old == Counter(record_signature(records[i], "new") for i in relevant if records[i]["new"])

assert runtime["original_vector_test_passed_twice"] and runtime["original_array_test_passed_twice"]
assert all(runtime["vector_line_hits"][str(i)] > 0 for i in (86, 88, 91))
assert all(runtime["array_line_hits"][str(i)] > 0 for i in (76, 80))
assert all(runtime["observed"][f"vector:{i}"]["parts_type"] == "dict" for i in (86, 88, 91))
assert runtime["observed"]["array:76"]["expr_type"] == "ArrayDiagonal"
assert runtime["observed"]["array:80"]["explicit_type"] == "ImmutableDenseNDimArray"
assert runtime["scalar_substitution_control"]["error"] == "TypeError"
assert runtime["empty_diagonal_returns_scalar_without_as_explicit"]
assert negative["vector_subscript_failures"]["same"]["last_line"] == 91
assert negative["vector_subscript_failures"]["other"]["last_line"] == 88
assert all("not subscriptable" in x["error"] for x in negative["vector_subscript_failures"].values())
assert "no_such_array_method" in negative["missing_array_method"]

for sha, snapshot in counter.items():
    diagnostics = snapshot["diagnostics"]
    assert not [d for d in diagnostics if d["severity"] == "error" and d["range"]["start"]["line"] + 1 < 32]
    consumer = [d for d in diagnostics if d.get("rule") == "reportAttributeAccessIssue"
                and d["range"]["start"]["line"] + 1 == 33]
    assert len(consumer) == (6 if sha in ("a28cce407", "bd343ad2a") else 0)
    reveal = [d["message"] for d in diagnostics if d["severity"] == "information"]
    assert len(reveal) == 1
    assert ('"Unknown"' in reveal[0]) is (sha in ("b57fefae2", "2981f9f1c"))

output = {
    "ids": sorted(ids),
    "expected_removals": [2862, 2863, 2864],
    "expected_additions": [3415, 3416, 3417],
    "bounded_compatibility_regression": [3381],
    "separate_lost_array_consumer_error": True,
    "all_original_file_multisets_match_cached_sweeps": True,
    "all_overlays_preserve_original_diagnostics": True,
    "exact_parent_commit_file_deltas_equal_targets": True,
    "original_vector_and_array_tests_passed_twice": True,
    "scalar_and_iterable_custom_vector_controls_accepted_statically": True,
    "custom_vector_runtime": {
        "noniterable": runtime["scalar_substitution_control"],
        "unsubscriptable": negative["vector_subscript_failures"],
    },
    "original_array_runtime": runtime["observed"],
    "invalid_array_consumer_runtime": negative["missing_array_method"],
    "limitations": [
        "Custom vector and Expr subclasses are constructed controls, not original project fixture values.",
        "The original array test uses fixed nonempty diagonal indices; empty-diagonal construction can return a scalar.",
        "The separate lost-method control suppresses the new false as_explicit warning before testing the consumer.",
        "The full return union of unannotated SymPy constructors is not settled; no unconditional specification violation is claimed.",
        "An in-memory generated sympy._version shim is needed in this shallow primer checkout.",
    ],
}
(here / "sympy-vector-array-audit.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Verified exact seven-record transition, runtime controls, and separate lost array consumer.")
