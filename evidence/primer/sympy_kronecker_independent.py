import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
audit = json.loads((coordinator / "sympy-kronecker-audit.json").read_text(encoding="utf-8"))
static = json.loads((coordinator / "sympy-kronecker-static.json").read_text(encoding="utf-8"))
runtime = json.loads((coordinator / "sympy-kronecker-runtime.json").read_text(encoding="utf-8"))
versions = ("a28cce407", "c2b4c6d71", "bcdd89225", "2981f9f1c")
target_ids = {1693, 1694, 1695, 1696}
records = {
    item["id"]: item
    for item in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in target_ids
}
assert set(records) == target_ids == {item["id"] for item in audit["records"]}
for record in audit["records"]:
    assert all(record[key] == records[record["id"]][key] for key in
               ("id", "proj", "file", "line", "col", "attr", "kind", "old", "new", "attribution"))
for key, digest in (("target", "sha256"), ("overlay", "overlay_sha256"), ("probe", "probe_sha256")):
    assert hashlib.sha256(Path(static[key]).read_bytes()).hexdigest() == static[digest]
assert static["fixture_revision"] == runtime["fixture_revision"] and not static["fixture_status"]
env = dict(os.environ)
venv = Path(static["venv"])
env["VIRTUAL_ENV"] = str(venv)
env["PATH"] = str(venv / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic):
    a, b = diagnostic["range"]["start"], diagnostic["range"]["end"]
    return (
        a["line"] + 1, a["character"] + 1, b["line"] + 1, b["character"] + 1,
        diagnostic["severity"], diagnostic.get("rule"),
        diagnostic["message"].replace("\N{NO-BREAK SPACE}", " "),
    )


out = {"ids": sorted(target_ids), "versions": {}, "runtime_reused_from_coordinator": True}
for sha in versions:
    saved = static["builds"][sha]
    assert saved["cached_full_multiset_equal"] and saved["cached_count"] == 32
    assert saved["overlay_preserves_all_ordinary_diagnostics"] and not saved["missing_reveals"]
    assert len(saved["overlay_extra_diagnostics"]) == 1
    assert any(d[0] == 161 and d[4:] == saved["overlay_extra_diagnostics"][0][4:]
               for d in saved["original"]["diagnostics"])
    outputs = {}
    for kind in ("original", "overlay", "probe"):
        previous = saved[kind]
        proc = subprocess.run(
            previous["command"], cwd=previous["cwd"], env=env, encoding="utf-8",
            errors="replace", capture_output=True, timeout=180,
        )
        unexpected = [line for line in proc.stderr.splitlines() if not line.startswith("IMPORT_AUDIT ")]
        assert proc.returncode == previous["exit"] and not unexpected, (sha, kind, unexpected)
        if kind == "overlay":
            assert any(line.startswith("IMPORT_AUDIT ") for line in proc.stderr.splitlines())
        payload = json.loads(proc.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1
        diagnostics = [signature(d) for d in payload["generalDiagnostics"]]
        assert Counter(diagnostics) == Counter(map(tuple, previous["diagnostics"])), (sha, kind)
        outputs[kind] = {
            "command": previous["command"], "cwd": previous["cwd"], "exit": proc.returncode,
            "diagnostics": diagnostics, "matches_coordinator_complete_multiset": True,
        }
    for ident, record in records.items():
        expected = record["old"] if sha in versions[:2] else record["new"]
        rule = "reportArgumentType" if ident == 1696 else "reportIncompatibleMethodOverride"
        hits = [
            d for d in outputs["original"]["diagnostics"]
            if d[:2] == (record["line"], record["col"]) and d[4:6] == ("error", rule)
            and d[-1] == expected.replace("\N{NO-BREAK SPACE}", " ")
        ]
        assert len(hits) == 1
    errors = Counter(
        (d[0], d[5]) for d in outputs["probe"]["diagnostics"] if d[4] == "error"
    )
    assert errors == Counter({
        (29, "reportArgumentType"): 1, (30, "reportArgumentType"): 1,
        (31, "reportArgumentType"): 1, (35, "reportArgumentType"): 1,
        (37, "reportArgumentType"): 1, (51, "reportArgumentType"): 1,
    })
    out["versions"][sha] = outputs
    print(sha, "all three diagnostic multisets match", flush=True)

old = Counter(out["versions"]["c2b4c6d71"]["original"]["diagnostics"])
new = Counter(out["versions"]["bcdd89225"]["original"]["diagnostics"])
assert sorted((d[0], d[1]) for d in (old - new).elements()) == [(157, 9), (160, 9), (163, 9), (452, 34)]
assert sorted((d[0], d[1]) for d in (new - old).elements()) == [(157, 9), (160, 9), (163, 9), (452, 34)]
for ident in (1693, 1694, 1695):
    record = records[ident]
    assert record["old"].replace("Expr | Unknown | ImmutableDenseMatrix", "ImmutableDenseMatrix | Expr | Unknown") \
        == record["new"]
assert records[1696]["old"].replace('"Expr | Unknown" is not assignable',
                                    '"ImmutableDenseMatrix | Expr | Unknown" is not assignable') \
    == records[1696]["new"]
assert len(runtime["tests"]) == 10
assert all(test == {"untraced": "passed", "traced": "passed"} for test in runtime["tests"].values())
assert runtime["controls"]["canonicalize_matrix_is_input"]
assert runtime["controls"]["scaled_identity_result_type"].endswith("ImmutableDenseMatrix")
assert any(event["case"] == "constructed controls" and event["target"] == "commutative_rule"
           and event.get("result_type", "").endswith("ImmutableDenseMatrix") for event in runtime["events"])
out["recommendation"] = "expected message-detail changes within exercised contracts"
out["overlay_extra_duplicates_original"] = True
out["commutative_matrix_result_is_constructed"] = True
out["do_one_generic_signature_still_requires_endomorphic_callbacks"] = True
(here / "sympy-kronecker-independent-assessment.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Saved independent SymPy Kronecker assessment.")
