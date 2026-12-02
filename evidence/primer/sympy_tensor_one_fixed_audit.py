import hashlib
import json
from pathlib import Path


here = Path(__file__).resolve().parent
full = Path(r"Q:\src\primer-cmp\full")
read = lambda path: json.loads(path.read_text(encoding="utf-8"))
ledger = {record["id"]: record for record in read(here / "verification.json")}
prior = read(here / "sympy-test-handoffs-independent-audit.json")
runtime = read(here / "sympy-tensor-one-fixed-runtime.json")
identifiers = (3408, 3409, 3410)
versions = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
assert runtime["line_hits"] == {"1701": 16, "1707": 64, "1793": 1}
assert all(test == {"uninstrumented": "passed", "instrumented": "passed"} for test in runtime["tests"].values())
assert all(
    value["type"] == "TensMul"
    for observations in runtime["canonical_results"].values()
    for value in observations
)
assert runtime["one_is_expr"]
assert runtime["one_member_errors"]["index"].startswith("TypeError:")
assert runtime["one_member_errors"]["data"].startswith("AttributeError:")
results = {str(identifier): {} for identifier in identifiers}
snapshots = {}
for sha in versions:
    path = full / sha / "sympy.json"
    raw = path.read_bytes()
    payload = json.loads(raw)
    assert payload["summary"]["filesAnalyzed"] == 1568
    snapshots[sha] = hashlib.sha256(raw).hexdigest()
    for identifier in identifiers:
        record = ledger[identifier]
        assert record["category"] == "unverified" and record["attribution"] == "order-dep"
        location = {"line": record["line"] - 1, "character": record["col"] - 1}
        diagnostics = [
            item for item in payload["generalDiagnostics"]
            if item["file"].lower().endswith(record["file"].replace("/", "\\").lower())
            and item["range"]["start"] == location
        ]
        target = [item for item in diagnostics if item["message"] == record["new"]]
        expression = [
            item for item in diagnostics
            if ('type "Expr"' in item["message"] or 'class "Expr"' in item["message"])
        ]
        old = sha in ("a28cce407", "bd343ad2a")
        assert len(target) == int(not old), (identifier, sha, target)
        assert len(expression) == 1, (identifier, sha, diagnostics)
        if target:
            assert target[0]["range"] == expression[0]["range"]
            assert target[0]["rule"] == expression[0]["rule"]
        selected = prior["identities"][str(identifier)]["diagnostics"][f"selected:{sha}"]
        assert not any(item["message"] == record["new"] for item in selected)
        results[str(identifier)][sha] = {
            "same_start_diagnostics": diagnostics,
            "target_count": len(target),
            "existing_expr_count": len(expression),
            "selected_file_target_count": 0,
        }

output = here / "sympy-tensor-one-fixed-audit.json"
output.write_text(
    json.dumps({
        "ids": list(identifiers),
        "full_snapshot_sha256": snapshots,
        "runtime": str(here / "sympy-tensor-one-fixed-runtime.json"),
        "prior_audit": str(here / "sympy-test-handoffs-independent-audit.json"),
        "diagnostics": results,
        "conclusion": (
            "Three new fixed-fixture One warnings accompany existing broader same-span Expr warnings. "
            "The original fixtures return TensMul. One lacks the named members; general unannotated "
            "tensor returns are not proven to exclude One."
        ),
        "limitations": [
            "Original changed-file sweeps retained ORDER-DEP labels; full-project parent/commit snapshots bracket the change.",
            "Single-file replays omit these One additions, so they do not prove the full-project transition.",
        ],
    }, indent=2, ensure_ascii=False) + "\n",
    encoding="utf-8",
)
print("Verified full-project and selected-file scopes for", list(identifiers), ":", output)
