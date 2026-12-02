import json
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda p: json.loads(p.read_text(encoding="utf-8-sig"))
a = load(here / "pip-websockets-kornia-independent-static.json")
b = load(here / "parso-more-itertools-independent-static.json")
for project, names in (
    ("pip", ("hidden_original", "hidden_probe", "redirect_original", "redirect_probe")),
    ("websockets", ("original", "probe")),
    ("kornia", ("3.11:original", "3.11:probe", "3.12:original", "3.12:probe")),
):
    for name in names:
        versions = {k: v for k, v in a[project][name].items() if isinstance(v, dict)}
        assert len(versions) == 4
        assert all(v["matches_coordinator_complete_multiset"] for v in versions.values())
        if name.endswith("original") and not name.startswith("3.12"):
            assert all(v["coordinator_matches_cached_sweep"] for v in versions.values())
for project in ("parso", "more-itertools"):
    for name in ("original", "probe"):
        assert len(b[project][name]) == 4
        assert all(v["matches_coordinator_complete_multiset"] for v in b[project][name].values())
        if name == "original":
            assert all(v["coordinator_matches_cached_sweep"] for v in b[project][name].values())
assert a["pip"]["hidden_original"]["parent_commit_delta_exactly_selected_ids"] == [13]
assert a["pip"]["redirect_original"]["parent_commit_delta_exactly_selected_ids"] == [25]
assert a["websockets"]["original"]["parent_commit_delta_exactly_selected_ids"] == [36, 37]
assert a["kornia"]["3.11:original"]["parent_commit_delta_exactly_selected_ids"] == [8]
assert b["parso"]["parent_commit_delta_exactly_selected_id"] == 7
assert b["more-itertools"]["parent_commit_delta_exactly_selected_id"] == 0
assert a["pip"]["hidden_parent_comparison"]["exact_parent_build_was_not_replayed"]
assert a["pip"]["hidden_parent_comparison"]["actual_parent"].startswith("e80c92027")


def on_line(build, line, rule):
    return [d for d in build["diagnostics"]
            if d["range"]["start"]["line"] + 1 == line and d.get("rule") == rule]


for sha, v in a["pip"]["hidden_probe"].items():
    new = sha in ("b059e5b85", "2981f9f1c")
    assert len(on_line(v, 9, "reportAttributeAccessIssue")) == int(not new)
    assert len(on_line(v, 16, "reportAttributeAccessIssue")) == 1
    expected = 'Type of "other" is "HiddenText"' if new else 'Type of "other" is "object"'
    assert any(d["message"] == expected for d in v["diagnostics"])
for sha, v in a["pip"]["redirect_probe"].items():
    new = sha in ("2e965020b", "2981f9f1c")
    assert len(on_line(v, 12, "reportArgumentType")) == int(new)
    assert not on_line(v, 21, "reportArgumentType")
    assert len(on_line(v, 27, "reportArgumentType")) == int(new)
for sha, v in a["websockets"]["probe"].items():
    new = sha in ("81d8253e1", "2981f9f1c")
    assert len(on_line(v, 18, "reportCallIssue")) == int(not new)
    assert len(on_line(v, 23, "reportCallIssue")) == int(not new)
    assert len(on_line(v, 33, "reportCallIssue")) == int(new)
    assert not on_line(v, 38, "reportCallIssue")
    assert len(on_line(v, 43, "reportCallIssue")) == 1
for sha, v in a["kornia"]["3.11:probe"].items():
    new = sha in ("81d8253e1", "2981f9f1c")
    assert len(on_line(v, 5, "reportIncompatibleMethodOverride")) == int(not new)
    assert len(on_line(v, 10, "reportIncompatibleMethodOverride")) == 1
for v in a["kornia"]["3.12:probe"].values():
    assert len(on_line(v, 5, "reportIncompatibleMethodOverride")) == 1
    assert len(on_line(v, 10, "reportIncompatibleMethodOverride")) == 1
for sha, v in b["parso"]["probe"].items():
    new = sha in ("e6d4bda98", "2981f9f1c")
    messages = [d["message"] for d in v["diagnostics"] if d["severity"] == "information"]
    assert ('Type of "result" is "str | bool"' in messages) is new
    assert ('Type of "result" is "bool"' in messages) is new
    assert len(on_line(v, 20, "reportOperatorIssue")) == int(not new)
    assert len(on_line(v, 25, "reportOperatorIssue")) == int(not new)
for v in b["more-itertools"]["probe"].values():
    assert len(on_line(v, 11, "reportArgumentType")) == 2
    assert len(on_line(v, 21, "reportArgumentType")) == 1
    assert len(on_line(v, 28, "reportArgumentType")) == 1

for name in ("pip-hidden-redirect-independent-runtime.json", "websockets-independent-runtime.json"):
    rt = load(here / name)
    assert all(value is True for key, value in rt.items() if key != "python")
for name in ("parso-independent-runtime.json", "more-itertools-independent-runtime.json"):
    assert all(load(here / name)["checks"].values())
coordinator_kornia = load(other / "kornia-enum-audit.json")
for version in ("311", "314"):
    label = "3.11" if version == "311" else "3.14"
    local = load(here / f"kornia-enum-independent-runtime-{version}.json")
    assert local == coordinator_kornia["runtime"][label]["result"]
assert "4 passed" in (other / "pip-hidden-text-pytest.txt").read_text(encoding="utf-8")
assert "7 passed" in (other / "parso-version-pytest-retry.txt").read_text(encoding="utf-8")
assert "Ran 1 test" in (other / "websockets-existing-socket-unittest.txt").read_text(encoding="utf-8")
assert "Ran 4 tests" in (other / "more-itertools-derangements-unittest.txt").read_text(encoding="utf-8")
result = {
    "expected_ids": [0, 7, 8, 13, 36, 37], "regression_ids": [25],
    "checks": {
        "all_four_build_control_and_original_multisets_independently_replayed": True,
        "all_available_original_cached_multisets_match": True,
        "each_selected_file_parent_commit_delta_contains_only_target_diagnostics": True,
        "conditional_hidden_text_and_wrong_branch_controls": True,
        "redirect_real_and_invalid_nonempty_bytes_controls": True,
        "websockets_valid_and_invalid_socket_combinations": True,
        "kornia_old_and_new_python_contract_and_narrow_override_controls": True,
        "parso_ordinary_custom_and_non_tuple_result_controls": True,
        "nested_map_original_and_genuine_invalid_iterable_controls": True,
        "independent_runtime_checks_and_coordinator_original_tests": True,
    },
    "limitations": [
        "Pip HiddenText exact parent is not built; source-equivalent predecessor differs only in two Azure YAML files.",
        "Pip redirect warning is a bounded compatibility false positive; genuine mixed bytes are correctly rejected.",
        "WebSockets **kwargs can supply a socket: accepted no-argument serve and unknown-kwargs calls can still fail.",
        "Kornia runtime source-extracts metaclass and enum because torch is missing; Python 3.12+ has a wider base contract.",
        "Parso's custom string-returning comparison is a constructed operand, not an original test value.",
        "The more-itertools nested-map warning predates the change and is false for the exercised project inputs.",
    ],
}
(here / "small-handoffs-independent-audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Audited six expected changes and one bounded pip compatibility regression.")
