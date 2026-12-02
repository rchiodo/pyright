import ast
from collections import Counter
import json
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
records = {r["id"]: r for r in load("attributed.json")}
ids = {56, 57, 58, 60}
replay = load("small-project-independent-replay.json")
node_probe = load("small-pylint-node-replay.json")
runtime = {mode: load(f"small-{mode}-independent-runtime.json")
           for mode in ("pygithub", "pylint", "pytest-test", "pytest-control")}
assert len(replay) == 22 and all(entry["matches_handoff_multiset"] for entry in replay.values())
assert all(entry["matches_cached_sweep"] for key_name, entry in replay.items() if "|original|" in key_name)


def key(diagnostic):
    return (
        diagnostic["range"]["start"]["line"] + 1,
        diagnostic["range"]["start"]["character"] + 1,
        diagnostic["severity"],
        diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def record_key(record, side):
    if record[side] is None:
        return None
    return (record["line"], record["col"], record[side + "_sev"], record[side + "_rule"],
            record[side].replace("\N{NO-BREAK SPACE}", " "))


for project, parent, change, relevant in (
    ("pygithub", "361c8ffc3", "81d8253e1", {56, 57}),
    ("pylint", "e55d93481", "e6d4bda98", {58}),
    ("pytest", "361c8ffc3", "81d8253e1", {60}),
):
    assert all(records[i]["attr"] == change for i in relevant)
    counters = {}
    for version in (f"a28cce407-a28cce407", f"{parent}-{parent}", f"{change}-{change}",
                    f"2981f9f1c-2981f9f1c"):
        diagnostics = replay[f"{project}|original|{version}"]["diagnostics"]
        counters[version] = Counter(map(key, diagnostics))
        old = version.startswith(("a28cce407-", parent + "-"))
        for i in relevant:
            target = record_key(records[i], "old" if old else "new")
            opposite = record_key(records[i], "new" if old else "old")
            assert target is None or counters[version][target] == 1
            assert opposite is None or counters[version][opposite] == 0
    old, new = counters[f"{parent}-{parent}"], counters[f"{change}-{change}"]
    assert old - new == Counter(record_key(records[i], "old") for i in relevant if records[i]["old"])
    assert new - old == Counter(record_key(records[i], "new") for i in relevant if records[i]["new"])


def function_ranges(path):
    return {n.name: n for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.FunctionDef)}


def function_diagnostics(project, version, function):
    node = ranges[project][function]
    return [d for d in replay[f"{project}|probe|{version}"]["diagnostics"]
            if node.lineno <= d["range"]["start"]["line"] + 1 <= node.end_lineno]


ranges = {project: function_ranges(other / f"small_{project}_{filename}_probe.py")
          for project, filename in (("pylint", "optional_position"), ("pytest", "popen"))}
for sha, is_old in (("a28cce407-a28cce407", True), ("e55d93481-e55d93481", True),
                    ("e6d4bda98-e6d4bda98", False), ("2981f9f1c-2981f9f1c", False)):
    assert len(function_diagnostics("pylint", sha, "optional_positions")) == (0 if is_old else 1)
    assert not function_diagnostics("pylint", sha, "present_positions")
    assert len(function_diagnostics("pylint", sha, "definitely_invalid")) == 1
for sha, entry in node_probe.items():
    assert len([d for d in entry["diagnostics"] if d["severity"] == "error"]) == 1
    assert any(d["severity"] == "error" and d["range"]["start"]["line"] + 1 == 17
               for d in entry["diagnostics"])
    reveals = [d["message"] for d in entry["diagnostics"] if d["severity"] == "information"]
    assert any('is "AssignName"' in m for m in reveals)
    assert any('is "None"' in m for m in reveals)
    assert any("var_node: NodeNG" in m for m in reveals)

for sha, old in (("a28cce407-a28cce407", True), ("361c8ffc3-361c8ffc3", True),
                 ("81d8253e1-81d8253e1", False), ("2981f9f1c-2981f9f1c", False)):
    original = function_diagnostics("pytest", sha, "original_shape")
    assert any(d["severity"] == "information" and ('"IO[Any]"' if old else '"IO[str]"') in d["message"]
               for d in original)
    assert len([d for d in original if d["severity"] == "error"]) == (0 if old else 1)
    assert not function_diagnostics("pytest", sha, "original_shape_string_write")
    binary = function_diagnostics("pytest", sha, "binary_mode_with_union_stdout")
    assert any(d["severity"] == "information" and ('"IO[Any]"' if old else '"IO[bytes]"') in d["message"]
               for d in binary)
    text = function_diagnostics("pytest", sha, "text_mode_control")
    assert any(d["severity"] == "information" and ('"IO[Any]"' if old else '"IO[str]"') in d["message"]
               for d in text)
    assert len([d for d in text if d["severity"] == "error"]) == (0 if old else 1)
for swap, match in (("361c8ffc3-81d8253e1", "81d8253e1-81d8253e1"),
                    ("81d8253e1-361c8ffc3", "361c8ffc3-361c8ffc3")):
    assert Counter(map(key, replay[f"pytest|probe|{swap}"]["diagnostics"])) == Counter(
        map(key, replay[f"pytest|probe|{match}"]["diagnostics"])
    )

github = runtime["pygithub"]
assert github["pytest_exit"] == 0 and all(x["iterable"] and not x["iterator"] for x in github["reversed_values"])
assert github["yielded_items"] == [{"type": "Issue", "id": 4286936}]
pylint = runtime["pylint"]
assert len(pylint["comparisons"]) == 68 and len(pylint["actual_diagnostic_lines"]) == 14
assert pylint["expected_diagnostic_lines"] == pylint["actual_diagnostic_lines"]
assert set(pylint["constructed_missing_position_errors"]) == {
    "target_lineno", "target_col_offset", "variable_lineno", "variable_col_offset", "statically_accepted_probe"
}
assert all(message.startswith("TypeError:") for message in pylint["constructed_missing_position_errors"].values())
assert runtime["pytest-test"]["pytest_exit"] == 0
pytest = runtime["pytest-control"]
assert pytest["default_bytes_output"] == "hello" and pytest["text_stdout_binary_process"]
assert all(x.startswith("TypeError:") for x in pytest["text_mode_failures"].values())
assert pytest["default_string_write"].startswith("TypeError:")

result = {
    "ids": sorted(ids),
    "expected_removals": [56, 57],
    "expected_contract_warning": [58],
    "undetermined": [60],
    "original_file_sweeps_match": True,
    "all_twenty_two_independent_replays_match_handoff": True,
    "exact_parent_commit_deltas_equal_targets": True,
    "pylint_optional_position_probe": {
        "accepted_none_mutation_reveals": True,
        "invalid_string_position_rejected": True,
        "statically_accepted_probe_fails_at_runtime": True,
        "ordinary_parsed_comparisons_all_int": len(pylint["comparisons"]),
    },
    "pytest_probe": {"old_dynamic_stdin": "IO[Any]", "new_dynamic_stdin": "IO[str]",
                     "new_binary_no_kwargs": "IO[bytes]", "new_explicit_text": "IO[str]",
                     "reciprocal_swaps_follow_typeshed": True, "string_write_accepted_on_all_builds": True},
    "runtime": runtime,
    "limitations": [
        "The PyGithub test uses recorded HTTP replay, not live GitHub.",
        "Constructed missing-position Pylint controls mutate parsed nodes; ordinary source parsing was only observed to produce ints.",
        "Classifying the Pylint warning as expected is bounded to the mutable annotated NodeNG contract, not normal-parser behavior.",
        "Pytest default binary mode and text-mode kwargs have different actual stream types; one precise union verdict remains undetermined.",
        "The default-binary string-write consumer already passed under the old IO[Any], so the unsound consumer is not newly missed.",
        "Pytest checkout execution bootstraps generated _pytest._version from the pinned venv.",
    ],
}
(here / "small-project-independent-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Verified four target records, 22 cached handoff replays, and actual test and contract controls.")
