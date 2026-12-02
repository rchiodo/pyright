import ast
from collections import Counter
import json
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
records = {r["id"]: r for r in load("attributed.json")}
ids = {368, 369, 370, 1247, 1248, 1252}
replay = load("socket-handoff-independent-replay.json")
runtime = {mode: load(f"socket-{mode}-independent-runtime.json") for mode in ("trio", "mongo", "pyodide")}
coordinator = json.loads((other / "socket-getaddrinfo-audit.json").read_text(encoding="utf-8"))
assert len(replay) == 30
assert all(entry["matches_handoff_multiset"] for entry in replay.values())
assert all(entry["matches_cached_sweep"] for key, entry in replay.items()
           if key.split("|", 1)[0] in ("trio", "mongo", "pyodide"))
assert all(records[i]["attr"] == "81d8253e1" for i in ids)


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


for project, relative, relevant in (
    ("trio", r"src\trio\_socket.py", {368, 369}),
    ("trio", r"src\trio\_tests\test_socket.py", {370}),
    ("mongo", r"pymongo\asynchronous\helpers.py", {1247}),
    ("mongo", r"pymongo\synchronous\helpers.py", {1248}),
    ("pyodide", r"src\py\pyodide\webloop.py", {1252}),
):
    outputs = {}
    for version in ("a28cce407-a28cce407", "361c8ffc3-361c8ffc3",
                    "81d8253e1-81d8253e1", "2981f9f1c-2981f9f1c"):
        diagnostics = replay[f"{project}|{relative}|{version}"]["diagnostics"]
        outputs[version] = Counter(map(key, diagnostics))
        old = version.startswith(("a28cce407-", "361c8ffc3-"))
        for i in relevant:
            selected = record_key(records[i], "old" if old else "new")
            other_side = record_key(records[i], "new" if old else "old")
            assert selected is None or outputs[version][selected] == 1
            assert other_side is None or outputs[version][other_side] == 0
    parent, candidate = outputs["361c8ffc3-361c8ffc3"], outputs["81d8253e1-81d8253e1"]
    assert parent - candidate == Counter(record_key(records[i], "old") for i in relevant if records[i]["old"])
    assert candidate - parent == Counter(record_key(records[i], "new") for i in relevant if records[i]["new"])

old_type = ("list[tuple[AddressFamily, SocketKind, int, str, tuple[str, int] | "
            "tuple[str, int, int, int] | tuple[int, bytes]]]")
assert records[1252]["old"].count(old_type) == 2
assert records[1252]["old"].replace(old_type, "_GetAddrInfoResult") == records[1252]["new"]

probe_path = other / "socket_getaddrinfo_probe.py"
functions = {node.name: node for node in ast.parse(probe_path.read_text(encoding="utf-8")).body
             if isinstance(node, ast.FunctionDef)}
probe_prefix = "probe|socket_getaddrinfo_probe.py|"


def errors(version, function):
    node = functions[function]
    return [d for d in replay[probe_prefix + version]["diagnostics"] if d["severity"] == "error"
            and node.lineno <= d["range"]["start"]["line"] + 1 <= node.end_lineno]


parent = "361c8ffc3-361c8ffc3"
candidate = "81d8253e1-81d8253e1"
assert not errors(parent, "original_mongo_shape") and errors(candidate, "original_mongo_shape")
assert errors(parent, "original_trio_shape") and not errors(candidate, "original_trio_shape")
assert errors(parent, "check_ipv4_correlation") and not errors(candidate, "check_ipv4_correlation")
for version in (parent, candidate):
    assert not errors(version, "copy_before_widening")
    assert errors(version, "invalid_mutable_alias") and errors(version, "invalid_ipv6_shape")
for swap, match in (("361c8ffc3-81d8253e1", candidate), ("81d8253e1-361c8ffc3", parent)):
    assert Counter(map(key, replay[probe_prefix + swap]["diagnostics"])) == Counter(
        map(key, replay[probe_prefix + match]["diagnostics"])
    )
assert all(not entry["diagnostics"] for key_name, entry in replay.items() if key_name.startswith("trio-probe|"))

trio = runtime["trio"]
for host in ("127.0.0.1", "localhost"):
    assert all(row["kind_type"] == "SocketKind" for row in trio["trio"][host]["stream"])
    assert all(row["kind_type"] == "int" and row["kind_name"].startswith("AttributeError")
               for row in trio["trio"][host]["default"])
assert trio["original_fixture"][0]["kind_type"] == "int"
mongo = runtime["mongo"]
assert mongo["sync_is_sync"] and not mongo["async_is_sync"] and mongo["returns_distinct_lists"]
assert mongo["sync"] and mongo["async"] and mongo["constructed_alias_error"].startswith("IndexError:")
pyodide = runtime["pyodide"]
assert not pyodide["in_pyodide"] and pyodide["forwarded_arg_count"] == 6 and pyodide["resolved"]
assert pyodide["missing_arguments"].startswith("TypeError:")
assert coordinator["full_selected_file_replays_match_cached_sweeps"]
assert coordinator["probe_cross_swaps_follow_typeshed"]
assert "1 passed" in (other / "trio-getaddrinfo-pytest-retry.txt").read_text(encoding="utf-8-sig")

result = {
    "ids": sorted(ids),
    "expected_detail": [1252],
    "bounded_compatibility_regression": [1247, 1248],
    "undetermined": [368, 369, 370],
    "independent_complete_diagnostic_replays": len(replay),
    "selected_file_multisets_match_cached_sweeps": True,
    "exact_parent_commit_file_deltas_equal_targets": True,
    "reciprocal_analyzer_typeshed_swaps_follow_typeshed": True,
    "copy_and_invalid_alias_controls": True,
    "trio_default_kind_contract_failure_preexisting": True,
    "pyodide_old_and_new_message_differ_only_in_return_alias": True,
    "runtime": runtime,
    "limitations": [
        "Windows CPython 3.11.15 returns int zero for the observed default socket kind; behavior may vary by platform.",
        "The prior stdlib and Trio SocketKind declarations already described the default value inaccurately.",
        "Both versions accept the failing Trio consumer; the removed diagnostics concern family/address list compatibility.",
        "Generic mutable-list invariance is correct; the Mongo compatibility classification applies only to actual fresh stdlib results and observed inputs.",
        "The async Mongo else branch is normally unreachable when _IS_SYNC is False.",
        "The Pyodide witness used CPython with a host Future, not a browser or WebAssembly runtime.",
        "The initial Trio pytest attempt lacked its async plugin; its plugin-enabled retry passed.",
    ],
}
(here / "socket-handoff-independent-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Verified exact six-record transitions, 30 independent replays, and socket runtime controls.")
