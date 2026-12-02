from collections import Counter
import json
from pathlib import Path


here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
records = {record["id"]: record for record in load("attributed.json")}
ids = {*range(2728, 2732), *range(2751, 2755), *range(2921, 2925)}
groups = {
    "simplex": set(range(2728, 2732)),
    "test": set(range(2751, 2755)),
    "vector": set(range(2921, 2925)),
}
replay = load("sympy-simplex-vector-replay.json")
runtime = load("sympy-simplex-vector-runtime.json")
versions = replay["versions"]
assert set(versions) == {"a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"}
assert all(records[i]["attr"] == "b57fefae2" for i in ids)


def signature(diagnostic):
    return (
        diagnostic["range"]["start"]["line"] + 1,
        diagnostic["range"]["start"]["character"] + 1,
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def expected(record, side):
    if record[side] is None:
        return None
    return (
        record["line"], record["col"], record[side + "_sev"], record[side + "_rule"],
        record[side].replace("\N{NO-BREAK SPACE}", " "),
    )


for sha, outputs in versions.items():
    old = sha in ("a28cce407", "bd343ad2a")
    for kind, members in groups.items():
        file_output = outputs[kind]
        assert file_output["matches_cached_file_multiset"] is (kind != "vector")
        for side in ("only_in_replay", "only_in_sweep"):
            assert not [
                delta for delta in file_output["sweep_difference"][side]
                if (delta[1], delta[2]) in {(records[i]["line"], records[i]["col"]) for i in members}
            ]
        diagnostics = Counter(map(signature, file_output["diagnostics"]))
        for i in members:
            target = expected(records[i], "old" if old else "new")
            opposite = expected(records[i], "new" if old else "old")
            assert target is None or diagnostics[target] == 1, (sha, i, target)
            assert opposite is None or diagnostics[opposite] == 0, (sha, i, opposite)

    probe = outputs["probe"]["diagnostics"]
    errors = [d for d in probe if d["severity"] == "error"]
    assert {(d["range"]["start"]["line"] + 1, d.get("rule")) for d in errors} == {
        (16, "reportOperatorIssue"), (17, "reportOperatorIssue"),
        (27, "reportOperatorIssue"), (43, "reportReturnType"),
    }, (sha, errors)
    reveals = {d["range"]["start"]["line"] + 1: d["message"]
               for d in probe if d["severity"] == "information"}
    assert ("list[Unknown]" if old else "list[Expr]") in reveals[14]
    assert ("Self@AssocOp" if old else "Mul") in reveals[36]
    assert ("Self@AssocOp" if old else "Mul") in reveals[37]

for kind, members in groups.items():
    positions = {(records[i]["line"], records[i]["col"]) for i in members}
    old = Counter(s for s in map(signature, versions["bd343ad2a"][kind]["diagnostics"]) if s[:2] in positions)
    new = Counter(s for s in map(signature, versions["b57fefae2"][kind]["diagnostics"]) if s[:2] in positions)
    assert old - new == Counter(expected(records[i], "old") for i in members if records[i]["old"])
    assert new - old == Counter(expected(records[i], "new") for i in members if records[i]["new"])

assert runtime["original_tests_passed_twice"] == ["test_simplex", "test_lpmin_lpmax"]
assert all(runtime["line_hits"][name] for name in ("simplex:545", "simplex:546", "simplex:547", "test:137", "test:138"))
assert all(name == "MutableDenseMatrix" for name in runtime["matrix_parts"])
assert all("TypeError" in runtime["invalid_controls"][name] for name in ("negate_list", "multiply_list_matrix"))
assert runtime["invalid_controls"]["wrong_number_of_lists"].startswith("ValueError")
assert all(value == "NoneType" for value in runtime["vector_power_controls"]["VectorAdd"].values())
assert all(value.startswith("TypeError") for value in runtime["vector_power_controls"]["VectorMul"].values())
assert runtime["vector_separate_failure"].startswith("AttributeError: 'dict'")

output = {
    "ids": sorted(ids),
    "expected_simplex_message_details": sorted(groups["simplex"] | groups["test"]),
    "expected_vector_override_details": [2921, 2922],
    "expected_vector_override_removals": [2923, 2924],
    "target_identities_match_cached_sweeps_on_four_revisions": True,
    "simplex_file_multisets_match_cached_sweeps_on_four_revisions": True,
    "vector_file_multisets_match_cached_sweeps": False,
    "parent_commit_target_deltas_are_exact": True,
    "original_tests_passed_twice": runtime["original_tests_passed_twice"],
    "limitations": [
        "The original matrix and list=False paths cannot return lists; both versions already diagnose those valid operations.",
        "The list=True control demonstrates real nested and flat Expr lists but does not make the pre-existing false positives correct.",
        "The vector selected-file runs differ from full sweeps at unrelated lines 320, 322, and 412.",
        "Vector power controls cover ordinary VectorAdd and VectorMul instances; arbitrary subclasses are not proven safe.",
        "The typed Expr consumer accepts a Vector.separate override that returns a dict and fails at runtime on both builds.",
        "An in-memory generated sympy._version shim is needed in this shallow primer checkout.",
    ],
}
(here / "sympy-simplex-vector-audit.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Verified 12 target transitions, original tests, and bounded semantic controls.")
