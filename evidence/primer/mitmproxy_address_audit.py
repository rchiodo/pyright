import json
from collections import Counter
from pathlib import Path

root = Path(__file__).parent
records = {r["id"]: r for r in json.loads((root / "verification.json").read_text(encoding="utf-8"))}
expected = {
    211: ("test/mitmproxy/proxy/layers/quic/test__stream_layers.py", 725),
    212: ("test/mitmproxy/proxy/layers/test_tls.py", 522),
}
replays = {}
for sha, count in (("a28cce407", 1), ("3e6e26db5", 1), ("3a024b2f4", 0), ("2981f9f1c", 0)):
    replay = json.loads((root / f"mitmproxy-address-{sha}.json").read_text(encoding="utf-8-sig"))
    assert replay["summary"]["filesAnalyzed"] == 2
    replays[sha] = replay
    for record_id, (file, line) in expected.items():
        record = records[record_id]
        assert (
            record["proj"], record["file"], record["line"], record["col"],
            record["kind"], record["attr"], record["new"],
        ) == ("mitmproxy", file, line, 5, "removed", "3a024b2f4", None)
        hits = [
            d for d in replay["generalDiagnostics"]
            if d["file"].lower().replace("\\", "/").endswith("/" + file)
            and d["range"]["start"] == {"line": line - 1, "character": 4}
            and d.get("rule") == "reportIndexIssue" and d["message"] == record["old"]
        ]
        assert len(hits) == count, (sha, record_id, len(hits))
    print(sha, "both matches", count, "each")


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


parent = Counter(map(signature, replays["3e6e26db5"]["generalDiagnostics"]))
commit = Counter(map(signature, replays["3a024b2f4"]["generalDiagnostics"]))
assert sum((parent - commit).values()) == 2 and not (commit - parent)
runtime = json.loads((root / "mitmproxy_address_reduced.json").read_text(encoding="utf-8"))
observations = {o["id"]: o for o in runtime["observations"]}
assert observations.keys() == expected.keys()
assert all(observations[i]["line"] == line and observations[i]["instance_dict_type"] == "dict"
           and observations[i]["ordinary_setter_blocked"] and observations[i]["original_assignment_completed"]
           for i, (_, line) in expected.items())
print("Exact replays, selected-file delta, and extracted address witnesses verified.")
