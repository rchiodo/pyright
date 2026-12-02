import hashlib
import json
from pathlib import Path


HERE = Path(__file__).parent
OWNER = Path(
    r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804"
    r"\files\classify\verification.json"
)
SWEEPS = Path(r"Q:\src\primer-cmp\sweep")
records = {
    item["id"]: item
    for item in json.loads(OWNER.read_text(encoding="utf-8"))
    if item["id"] in {3475, 3480}
}
assert set(records) == {3475, 3480}
static_path = HERE / "zulip-colour-static-zulip-colour_original-colour_unsuppressed-colour_changing_property.json"
static = json.loads(static_path.read_text(encoding="utf-8"))["results"]
subclass_static = static["colour_changing_property"]
zulip_runtime = json.loads((HERE / "zulip-edit-history-runtime.json").read_text(encoding="utf-8"))
colour_runtime = json.loads((HERE / "colour-path-dynamic-runtime.json").read_text(encoding="utf-8"))
colour_tests = json.loads((HERE / "colour-original-tests-independent.json").read_text(encoding="utf-8"))
minimal = json.loads((HERE / "colour-asymmetric-property-minimal-replay.json").read_text(encoding="utf-8"))
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
prior_static = json.loads(
    (coordinator / "zulip-colour-static-zulip-colour_original-colour_unsuppressed.json").read_text(encoding="utf-8")
)["results"]
prior_static["colour_changing_property"] = json.loads(
    (coordinator / "zulip-colour-static-colour_changing_property.json").read_text(encoding="utf-8")
)["results"]["colour_changing_property"]


def signature(diagnostic):
    return diagnostic["severity"], diagnostic.get("rule"), diagnostic["range"], diagnostic["message"]


for case in static:
    for revision in static[case]:
        fresh = static[case][revision]["output"]["generalDiagnostics"]
        prior = prior_static[case][revision]["output"]["generalDiagnostics"]
        assert [signature(d) for d in fresh] == [signature(d) for d in prior], (case, revision)


def target_diagnostics(output, record):
    return [
        diagnostic
        for diagnostic in output["generalDiagnostics"]
        if diagnostic["file"].replace("\\", "/").casefold().endswith(
            "/" + record["file"].casefold()
        )
        and diagnostic["range"]["start"]
        == {"line": record["line"] - 1, "character": record["col"] - 1}
    ]


def sweep(record_id, project, revision, expected_side, expected_files):
    path = SWEEPS / revision / f"{project}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["summary"]["filesAnalyzed"] == expected_files
    found = target_diagnostics(data, records[record_id])
    expected = records[record_id][expected_side] if expected_side else None
    assert len(found) == (1 if expected is not None else 0), (path, found)
    if found:
        assert found[0]["message"] == expected
    return {
        "snapshot": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "files_analyzed": expected_files,
        "target_diagnostics": found,
    }


zulip_sweeps = {
    revision: sweep(3475, "zulip", revision, side, 3)
    for revision, side in (
        ("a28cce407", "old"),
        ("1d83ed0d0", "old"),
        ("e73e6c209", None),
        ("2981f9f1c", None),
    )
}
colour_sweeps = {
    revision: sweep(3480, "colour", revision, side, 1)
    for revision, side in (
        ("a28cce407", None),
        ("02c7b9480", None),
        ("eb175addd", "new"),
        ("2981f9f1c", "new"),
    )
}

control_source = (HERE / "zulip_edit_history_type_probe.py").read_text(encoding="utf-8")
markers = {
    name: next(
        number
        for number, line in enumerate(control_source.splitlines(), 1)
        if f"# {name}" in line
    )
    for name in ("guarded_original", "unguarded_control", "unrelated_guard_control")
}
zulip_controls = {}
for revision, run in static["zulip"].items():
    actual = [
        item["range"]["start"]["line"] + 1
        for item in run["output"]["generalDiagnostics"]
        if item.get("rule") == "reportTypedDictNotRequiredAccess"
    ]
    assert len(actual) == len(set(actual))
    expected = [markers["unguarded_control"], markers["unrelated_guard_control"]]
    if revision in {"a28cce407", "1d83ed0d0"}:
        expected.append(markers["guarded_original"])
    assert sorted(actual) == sorted(expected), (revision, actual)
    zulip_controls[revision] = {"diagnostic_lines": actual, "markers": markers}

colour_controls = {}
for revision in ("a28cce407", "02c7b9480", "eb175addd", "2981f9f1c"):
    original = static["colour_original"][revision]["output"]["generalDiagnostics"]
    unsuppressed = static["colour_unsuppressed"][revision]["output"]["generalDiagnostics"]
    assert all(item["range"]["start"]["line"] + 1 == 1014 for item in original + unsuppressed)
    original_rules = [item.get("rule") for item in original]
    unsuppressed_rules = [item.get("rule") for item in unsuppressed]
    if revision in {"a28cce407", "02c7b9480"}:
        assert original_rules == [] and unsuppressed_rules == ["reportArgumentType"]
    else:
        assert original_rules == ["reportUnnecessaryTypeIgnoreComment"] and unsuppressed_rules == []
    assert not subclass_static[revision]["output"]["generalDiagnostics"]
    colour_controls[revision] = {
        "original_rules": original_rules,
        "unsuppressed_rules": unsuppressed_rules,
        "changing_subclass_diagnostics": [],
    }

colour_source = Path(colour_runtime["source"]).read_bytes()
overlay = (HERE / "colour_unsuppressed_tm2714.py").read_bytes()
assert colour_source.count(b"self.path  # pyright: ignore") == 1
assert overlay == colour_source.replace(b"self.path  # pyright: ignore", b"self.path")
assert zulip_runtime["original_test_result"] == "passed"
assert {
    item["key"] for item in zulip_runtime["traced_guarded_accesses"]
} == {"timestamp", "user_id", "topic", "prev_topic", "stream", "prev_stream"}
assert zulip_runtime["inconsistent_dict_subclass_error"] == "KeyError('timestamp')"
assert colour_runtime["subclass_property_returns"] == ["not-used.spdx", None]
assert colour_runtime["subclass_exception"].startswith("TypeError:")
assert colour_tests["exit_code"] == 0 and "2 passed" in colour_tests["stdout"]
assert "Stable getter succeeded; changing getter raised AttributeError" in minimal["runtime_stdout"]
for revision, expected in (
    ("a28cce407", ["reportOptionalMemberAccess"]), ("02c7b9480", ["reportOptionalMemberAccess"]),
    ("eb175addd", []), ("2981f9f1c", []),
):
    diagnostics = minimal["results"][revision]["output"]["generalDiagnostics"]
    assert [d.get("rule") for d in diagnostics] == expected
    assert all(d["range"]["start"]["line"] == 7 for d in diagnostics)

output = {
    "zulip_3475": {
        "recommendation": "Expected removal for normal TypedDict/plain-dict inputs; dynamic mappings can violate the membership contract.",
        "original_project_sweeps": zulip_sweeps,
        "static_negative_controls": zulip_controls,
        "original_extracted_test_and_runtime_trace": str(HERE / "zulip-edit-history-runtime.json"),
        "runtime_guarded_access_count": len(zulip_runtime["traced_guarded_accesses"]),
        "runtime_keys": sorted({item["key"] for item in zulip_runtime["traced_guarded_accesses"]}),
        "remaining_same_line_warning": "The original sweep retains a separate reportGeneralTypeIssues assignment diagnostic across all four builds.",
        "limits": zulip_runtime["limitations"],
    },
    "colour_3480": {
        "recommendation": "Expected unnecessary-ignore warning for the ordinary base-class getter, qualified by an accepted changing-getter subclass that exposes a narrowing limitation.",
        "original_project_sweeps": colour_sweeps,
        "original_and_unsuppressed_controls": colour_controls,
        "runtime_trace": str(HERE / "colour-path-dynamic-runtime.json"),
        "original_pytest": {
            "independent_replay": str(HERE / "colour-original-tests-independent.json"),
            "tests": [
                "colour/io/tests/test_tm2714.py::TestIES_TM2714_Sd::test_read",
                "colour/io/tests/test_tm2714.py::TestIES_TM2714_Sd::test_raise_exception_read",
            ],
            "result": "2 passed, 1 SciPy-missing warning",
        },
        "limits": colour_runtime["limitations"],
        "separate_minimal_narrowing_tradeoff": str(HERE / "colour-asymmetric-property-minimal-replay.json"),
    },
    "static_replay": str(static_path),
    "subclass_static_replay": str(static_path),
    "fresh_static_signatures_match_coordinator": True,
}
path = HERE / "zulip-colour-diagnostic-audit.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Validated exact Zulip and Colour message transitions and static/runtime controls.")
print("Saved", path)
