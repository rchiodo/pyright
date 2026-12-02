from collections import Counter
import json
from pathlib import Path


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
load = lambda name: json.loads((here / name).read_text(encoding="utf-8"))
records = {record["id"]: record for record in load("attributed.json")}
cki = load("cki-handoff-independent-replay.json")
manticore = load("manticore-handoff-independent-replay.json")
jax = load("jax-handoff-independent-replay.json")
cki_runtime = load("cki-independent-runtime.json")
manticore_runtime = load("manticore-pstats-independent-runtime.json")
jax_runtime = load("jax-protocol-independent-runtime.json")


def signature(diagnostic):
    a = diagnostic["range"]["start"]
    return (
        diagnostic["file"].replace("/", "\\").lower(),
        a["line"] + 1, a["character"] + 1, diagnostic["severity"],
        diagnostic.get("rule"), diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


def record_signature(record, side):
    if record[side] is None:
        return None
    return (
        record["line"], record["col"], record[side + "_sev"], record[side + "_rule"],
        record[side].replace("\N{NO-BREAK SPACE}", " "),
    )


def short(diagnostic):
    return signature(diagnostic)[1:]


def verify_delta(before, after, ids):
    old = Counter(map(short, before))
    new = Counter(map(short, after))
    assert old - new == Counter(record_signature(records[i], "old") for i in ids if records[i]["old"])
    assert new - old == Counter(record_signature(records[i], "new") for i in ids if records[i]["new"])


for relative, ids in (
    (r"cki_lib\messagequeue.py", {235, 236, 240}),
    (r"tests\test_misc.py", {239}),
):
    prefix = f"cki|{relative}|"
    outputs = [cki[prefix + v + "-" + v] for v in ("a28cce407", "361c8ffc3", "81d8253e1", "2981f9f1c")]
    assert all(x["matches_handoff_multiset"] and x["matches_cached_sweep"] for x in outputs)
    verify_delta(outputs[1]["diagnostics"], outputs[2]["diagnostics"], ids)

prefix = r"cki-literals|tests\test_messagequeue.py|"
outputs = [cki[prefix + v + "-" + v] for v in ("a28cce407", "e55d93481", "e6d4bda98", "2981f9f1c")]
assert all(x["matches_handoff_multiset"] and x["matches_cached_sweep"] for x in outputs)
verify_delta(outputs[1]["diagnostics"], outputs[2]["diagnostics"], {237, 238})

for version, expected in (
    ("361c8ffc3-361c8ffc3", "Any"),
    ("81d8253e1-81d8253e1", "str | None"),
    ("361c8ffc3-81d8253e1", "str | None"),
    ("81d8253e1-361c8ffc3", "Any"),
):
    result = next(value for label, value in cki.items() if label.startswith("cki-probe|") and label.endswith(version))
    diagnostics = result["diagnostics"]
    assert any(d["severity"] == "information" and d["range"]["start"]["line"] == 10
               and f'"{expected}"' in d["message"] for d in diagnostics)
    errors = [d for d in diagnostics if d["severity"] == "error"]
    assert len(errors) == (expected != "Any")
    assert all(d.get("rule") == "reportArgumentType" and d["range"]["start"]["line"] == 11 for d in errors)
    assert not [d for d in diagnostics if d["severity"] == "error" and d["range"]["start"]["line"] == 19]

literal_probe = [value for label, value in cki.items() if label.startswith("cki-literals-probe|")]
assert len(literal_probe) == 4
assert all([(d["range"]["start"]["line"] + 1, d.get("rule")) for d in value["diagnostics"]
            if d["severity"] == "error"] == [(13, "reportArgumentType")] for value in literal_probe)

for name, data, parent, change, ids in (
    ("manticore-pstats", manticore, "d4b91d37b", "824f8ab0b", {105, 106}),
    ("jax-protocol-detail", jax, "bcdd89225", "3c6d80ab9", {330, 331, 339}),
):
    assert all(value["matches_handoff_multiset"] and value["matches_cached_sweep"] for value in data.values())
    verify_delta(data[f"{name}|{parent}"]["diagnostics"], data[f"{name}|{change}"]["diagnostics"], ids)

assert cki_runtime["pytest_exit"] == 0 and len(cki_runtime["tests"]) == 4
assert {x["manual_ack"] for x in cki_runtime["trace"]["tuple"]} == {True, False}
assert cki_runtime["trace"]["stream"] and all(
    x["is_buffered"] and not x["is_raw"] for x in cki_runtime["trace"]["stream"]
)
assert {key: value["type"] for key, value in cki_runtime["consumer_cases"].items()} == {
    "normal": "str", "empty": "str", "invalid_utf8": "bytes", "dead_letter": "str",
}
assert cki_runtime["none_encode_error"].startswith("AssertionError")
assert cki_runtime["invalid_bytes_consumer_error"].startswith("AttributeError")
assert [entry[0] for entry in manticore_runtime["events"]] == [327, 329]
assert manticore_runtime["combined_stats_match"] and manticore_runtime["marshal_roundtrip_matches"]
assert len(jax_runtime["results"]) == 8
assert sum(x.get("line") == 517 for x in jax_runtime["events"]) == 6
assert any(x.get("line") == 342 and x["updated"] == "DynamicJaxprTracer" for x in jax_runtime["events"])
assert jax_runtime["none_axis_error"].startswith("TypeError")

result = {
    "expected_ids": [105, 106, 235, 236, 237, 238, 239, 330, 331, 339],
    "bounded_compatibility_regression_ids": [240],
    "independent_static_multisets": {"cki": len(cki), "manticore": len(manticore), "jax": len(jax)},
    "exact_parent_to_change_deltas": True,
    "cki_reciprocal_typeshed_swap": True,
    "cki_original_tests": cki_runtime["tests"],
    "cki_route_cases": cki_runtime["consumer_cases"],
    "manticore_original_profiler_calls": manticore_runtime["events"],
    "jax_cases": jax_runtime["results"],
    "limitations": [
        "cki ordinary-delivery classification does not establish a broker guarantee for arbitrary invalid bytes.",
        "cki route stubs may correctly permit None on a newly constructed Deliver before valid wire decoding.",
        "The cki invalid-UTF-8 consumer is a constructed encoded frame; the old Any also accepted the bad consumer.",
        "Original cki runtime tests ran on Linux Python 3.14 rather than the static Python 3.11 target.",
        "Manticore plugin ran with unrelated smtlib and package initialization stubbed and an in-memory context.",
        "JAX MPMD method bodies ran on CPU with assertion shims, not TPU class setup or kernel execution.",
        "Existing message warnings are not necessarily valid on the witnessed runtime inputs.",
    ],
}
(here / "remaining-handoffs-independent-audit.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Verified 11 target diagnostic transitions and independent runtime controls.")
