import hashlib
import json
import os
import shutil
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp")
PROJECT = ROOT / r"base\projects\scikit-learn"
SOURCE = PROJECT / r"sklearn\preprocessing\tests\test_polynomial.py"
VENV = PROJECT.parent / "_scikit-learn_venv"
SNAPSHOTS = ROOT / r"bis\packages\snap"
OVERLAY = HERE / "sklearn_polynomial_output_overlay.js"
NODE = shutil.which("node")
assert NODE
records = {item["id"]: item for item in json.loads((HERE / "verification.json").read_bytes())
           if item["id"] in (638, 639, 640)}
assert set(records) == {638, 639, 640}
files = sorted({item["file"].replace("/", "\\") for item in json.loads((HERE / "diags.json").read_bytes())
                if item["proj"] == "scikit-learn"})
assert len(files) == 68
source = SOURCE.read_text(encoding="utf-8")
source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
lines = source.splitlines()
env = dict(os.environ, VIRTUAL_ENV=str(VENV))
env["PATH"] = str(VENV / "Scripts") + os.pathsep + env["PATH"]
env["NODE_OPTIONS"] = "--max-old-space-size=8192"
env["PYTHONIOENCODING"] = "utf-8"
env["PYTHONDONTWRITEBYTECODE"] = "1"
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def key(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "severity", "message", "rule", "range") if name in diagnostic},
        sort_keys=True, ensure_ascii=False,
    )


def run(revision, overlay):
    snapshot = SNAPSHOTS / revision
    cli = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    entry = (
        f"require({json.dumps(str(OVERLAY))})({json.dumps(str(snapshot))},{json.dumps(str(SOURCE))})"
        if overlay else
        f"require({json.dumps(str(cli))}).main()"
    )
    command = [NODE, "-e", entry, "--", "--outputjson", "--typeshedpath", str(snapshot / "typeshed"), *files]
    process = subprocess.run(command, cwd=PROJECT, env=env, encoding="utf-8", capture_output=True, timeout=600)
    assert process.returncode == 1, (revision, overlay, process.returncode, process.stderr)
    if overlay:
        assert process.stderr and set(process.stderr.splitlines()) == {"Instrumented polynomial output"}
    else:
        assert not process.stderr, process.stderr
    payload = json.loads(process.stdout)
    assert payload["summary"]["filesAnalyzed"] == 68
    path = HERE / f"sklearn-polynomial-output-{'overlay' if overlay else 'original'}-{revision}.json"
    path.write_text(process.stdout, encoding="utf-8")
    return {"command": command, "cwd": str(PROJECT), "output": str(path), "payload": payload}


def target_check(payload, expected):
    for record in records.values():
        target = [
            item for item in payload["generalDiagnostics"]
            if item["file"].casefold() == str(SOURCE).casefold()
            and item.get("rule") == "reportArgumentType"
            and item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
        ]
        assert len(target) == 1 and target[0]["severity"] == "error"
        assert target[0]["message"] == record[expected], (record["id"], target[0]["message"])


parent = run("e4967c79c", False)
target_check(parent["payload"], "old")
print("Exact parent original scope reproduced all three old messages", flush=True)

result = {
    "ids": sorted(records), "source": str(SOURCE), "source_sha256": source_hash,
    "scope": 68, "original_parent": {k: v for k, v in parent.items() if k != "payload"}, "builds": {},
}
for revision, expected in (("e4967c79c", "old"), ("a07bbdeae", "new")):
    overlay = run(revision, True)
    payload = overlay["payload"]
    target_check(payload, expected)
    original = parent["payload"] if revision == "e4967c79c" else json.loads(
        (ROOT / "sweep" / revision / "scikit-learn.json").read_bytes()
    )
    assert original["summary"]["filesAnalyzed"] == 68
    injected, ordinary = [], []
    for diagnostic in payload["generalDiagnostics"]:
        is_target = diagnostic["file"].casefold() == str(SOURCE).casefold()
        line = diagnostic["range"]["start"]["line"] + 1
        character = diagnostic["range"]["start"]["character"]
        added = is_target and (
            line > len(lines) or
            (line in (679, 750, 1400) and character >= len(lines[line - 1]))
        )
        (injected if added else ordinary).append(diagnostic)
    before = Counter(map(key, original["generalDiagnostics"]))
    after = Counter(map(key, ordinary))
    result["builds"][revision] = {
        **{k: v for k, v in overlay.items() if k != "payload"},
        "target_messages": expected, "ordinary_matches_original": before == after,
        "original_only_count": sum((before - after).values()),
        "overlay_only_count": sum((after - before).values()),
        "injected": injected,
    }
    print(revision, "ordinary match", before == after, "injected", len(injected), flush=True)
    for diagnostic in injected:
        print(diagnostic["range"]["start"]["line"] + 1, diagnostic.get("rule", "info"),
              diagnostic["message"].splitlines()[0], flush=True)

assert source_hash == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
(HERE / "sklearn-polynomial-output-static.json").write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("Saved static polynomial evidence", flush=True)
