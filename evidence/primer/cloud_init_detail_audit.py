import ast
import hashlib
import json
import subprocess
from pathlib import Path

here = Path(__file__).resolve().parent
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
static = load("cloud-init-detail-static.json")
runtime = load("cloud-init-detail-runtime.json")
consumers = load("cloud-init-detail-consumers.json")
bytes_minimal = load("cloud-init-bytes-path-minimal-replay.json")
sentinel = load("cloud-init-sentinel-minimal-replay.json")
suppression = load("cloud-init-suppression-replay.json")
records = {item["id"]: item for item in load("attributed.json") if item["id"] in (797, 798, 799, 800)}
assert set(records) == set(static["ids"]) == {797, 798, 799, 800}
assert all(
    build["cached_full_multiset_equal"] and build["overlay_preserves_all_ordinary_diagnostics"]
    for build in static["builds"].values()
)
assert static["fixture_status"] == ""
fixture = Path(static["fixture"])
assert subprocess.check_output(["git", "-C", str(fixture), "rev-parse", "HEAD"], text=True).strip() == (
    "d8f758fcc2bd6d440b94e9baf4045959fc0df26a"
)
assert subprocess.check_output(["git", "-C", str(fixture), "--no-pager", "status", "--short"], text=True) == ""
assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
           for path, digest in static["source_hashes"].items())
for side in ("removed", "added"):
    pairs = static["parent_commit_delta"][side]
    assert len(pairs) == 4
    for identifier, record in records.items():
        name = record["file"].replace("/", "\\").lower()
        text = record["old" if side == "removed" else "new"].replace("\N{NO-BREAK SPACE}", " ")
        rule = record["old_rule" if side == "removed" else "new_rule"]
        hits = [entry for entry in pairs if entry[0].endswith(name) and entry[1:3] == [
            record["line"], record["col"]
        ] and entry[6:] == [rule, text]]
        assert len(hits) == 1, (side, identifier, hits)
for sha, build in static["builds"].items():
    smartos = [d for d in build["original"]["diagnostics"] if
               d["file"].lower().endswith("datasourcesmartos.py")
               and d["range"]["start"]["line"] == 709]
    assert any(d.get("rule") == "reportAttributeAccessIssue" and 'class "bytes"' in d["message"]
               for d in smartos)
assert runtime["network"]["original_test_bodies_passed"] == ["test_is_up_true", "test_is_up_false"]
assert runtime["network"]["wrapper_states"] == {
    "up": True, "unknown": True, "down": False, "incomprehensible": False, "missing": False
}
assert runtime["smartos"]["binary_encoded"]["line"] == runtime["smartos"]["none_subclass_encode"]["line"] == 710
assert runtime["smartos"]["none_subclass_strip"]["line"] == 715
assert runtime["smartos"]["binary_stripped"]["result_type"] == "bytes"
assert runtime["openstack"]["types"] == ["str"] * 3
assert runtime["openstack"]["accepted_subclass_bytes_path"]["types"] == ["bytes"] * 3
assert runtime["openstack"]["accepted_subclass_bytes_path"]["consumer_exception"] == "AttributeError"

consumer_source = here / "cloud_init_detail_consumers.py"
tree = ast.parse(consumer_source.read_text(encoding="utf-8"))
classes = {x.name: x for x in tree.body if isinstance(x, ast.ClassDef)}
valid_ranges = [
    (classes[name].lineno, classes[name].end_lineno) for name in ("BytesPathReader", "ObjectClient", "NoneClient")
]
bad_override = classes["InvalidAnnotatedPathReader"].body[0].lineno
for sha, build in consumers.items():
    diagnostics = build["diagnostics"]
    assert not [
        d for d in diagnostics if d["severity"] != "information" and
        any(first <= d["range"]["start"]["line"] + 1 <= last for first, last in valid_ranges)
    ]
    assert any(d.get("rule") == "reportIncompatibleMethodOverride"
               and d["range"]["start"]["line"] + 1 == bad_override for d in diagnostics)
    assert any(d.get("rule") == "reportReturnType" and d["range"]["start"]["line"] + 1 == 11
               for d in diagnostics)
    for line, rule in ((17, "reportAttributeAccessIssue"), (18, "reportArgumentType")):
        assert any(d.get("rule") == rule and d["range"]["start"]["line"] + 1 == line
                   for d in diagnostics) is (sha in ("b57fefae2", "2981f9f1c"))

for sha, build in bytes_minimal["builds"].items():
    assert build["exit"] == 0
    assert len(build["diagnostics"]) == 1 and build["diagnostics"][0]["severity"] == "information"
    expected = "list[Unknown]" if sha in ("a28cce407", "bd343ad2a") else "list[str]"
    assert build["diagnostics"][0]["message"].endswith(f'is "{expected}"')
assert bytes_minimal["runtime"]["exit"] == 0 and "AttributeError" in bytes_minimal["runtime"]["stdout"]
assert bytes_minimal["runtime"]["stderr"].strip() == "Runtime type is 'list'"

sentinel_source = here / "cloud_init_sentinel_minimal.py"
sentinel_lines = sentinel_source.read_text(encoding="utf-8").splitlines()
sentinel_tree = ast.parse("\n".join(sentinel_lines))
client = next(node for node in sentinel_tree.body if isinstance(node, ast.ClassDef) and node.name == "Client")
get = next(node for node in client.body if isinstance(node, ast.FunctionDef) and node.name == "get")
operation_lines = {
    index for index, line in enumerate(sentinel_lines, 1)
    if get.lineno <= index <= get.end_lineno
    and line.strip() in ("value = value.encode()", "value = value.strip()")
}
assert len(operation_lines) == 2
for sha, build in sentinel["builds"].items():
    errors = [d for d in build["diagnostics"] if d["severity"] == "error"]
    if sha in ("a28cce407", "bd343ad2a"):
        assert len(errors) == 2 and {d["range"]["start"]["line"] + 1 for d in errors} == operation_lines
        assert all(d.get("rule") == "reportOptionalMemberAccess" for d in errors)
    else:
        assert not errors
    targets = suppression[sha]["target_diagnostics"]
    assert all(len(targets[str(line)]) == (1 if sha in ("a28cce407", "bd343ad2a") else 0)
               for line in (710, 715))
assert sentinel["runtime"]["stdout"].count("AttributeError") == 2

audit = {
    "ids": [797, 798, 799, 800],
    "recommendations": {"797": "verified-expected", "798": "unverified",
                        "799": "unverified", "800": "verified-regression"},
    "parent": "bd343ad2adbbdedbfb748fc96a0fae7c0558d304",
    "commit": "b57fefae2650597bd1a0f7fb3ce821015c25d317",
    "fixture": str(fixture), "fixture_revision": static["fixture_revision"],
    "checks": {
        "all_target_full_messages_ranges_rules_and_severities_match": True,
        "all_original_file_multisets_match_sweeps": True,
        "all_overlays_preserve_original_diagnostics": True,
        "parent_commit_file_delta_exactly_four_replacements": True,
        "constructed_bytes_subclass_accepted_by_all_builds": True,
        "annotated_incompatible_override_rejected_by_all_builds": True,
        "list_str_inference_excludes_constructed_bytes_subclass_result": True,
        "prior_unknown_consumer_was_already_accepted": True,
        "sentinel_subclass_none_catches_lost_optional_rule_when_attribute_rule_disabled": True,
        "smartos_binary_encode_error_preexists_on_all_builds": True,
        "network_original_state_test_bodies_pass": True,
        "original_cloud_init_fixture_remains_clean": True,
    },
    "summary": {
        "797": "The refinement Unknown | Literal[False] to bool is witnessed for normal state values; "
               "the existing str return complaint remains.",
        "798_799": "Both diagnostic rules change. Concrete base protocol returns sentinel/text/bytes, "
                   "but a statically accepted constructed None-returning override reaches both errors. "
                   "With the attribute rule disabled and optional rule enabled, both previous warnings disappear. "
                   "Whether the old coincidental None warning versus new object classification counts as a "
                   "regression is unresolved; with default rules the object warnings remain.",
        "800": "The new list[str] description matches the original concrete class but excludes bytes "
               "returned by a statically accepted constructed path override. The old list[Unknown] "
               "also accepted the unsafe consumer; the new regression is wrong concrete inference.",
    },
    "limitations": runtime["limitations"],
}
(here / "cloud-init-detail-audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
print("Cloud-init four-record static, suppression, subclass and runtime assertions passed.")
