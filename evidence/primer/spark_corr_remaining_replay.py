from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\spark")
VENV = ROOT.parent / "_spark_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
SWEEPS = Path(r"Q:\src\primer-cmp\sweep")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
SOURCE = ROOT / r"python\pyspark\pandas\tests\computation\test_corr.py"
PROBE = HERE / "spark_corr_remaining_probe.py"
CONFIG = HERE / "spark-pandas-udf-minimal-config.json"
VERSIONS = ("a28cce407", "7104312c0", "361c8ffc3", "2981f9f1c")
records = {
    item["id"]: item
    for item in json.loads((HERE / "verification.json").read_text(encoding="utf-8"))
    if item["id"] in (3549, 3550)
}
assert len(records) == 2
markers = {
    line.split("# ", 1)[1]: index
    for index, line in enumerate(PROBE.read_text(encoding="utf-8").splitlines(), 1)
    if "# " in line
}
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(VENV),
    "PATH": str(VENV / "Scripts") + os.pathsep + env["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def key(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "range", "severity", "rule", "message") if name in diagnostic},
        sort_keys=True,
        ensure_ascii=False,
    ).casefold()


output = {
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "probe": str(PROBE),
    "probe_sha256": hashlib.sha256(PROBE.read_bytes()).hexdigest(),
    "markers": markers,
    "builds": {},
}
for sha in VERSIONS:
    snapshot = SNAPSHOTS / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    common = [str(NODE), "-e", f"require({json.dumps(str(entry))}).main()", "--",
              "--outputjson", "--typeshedpath", str(snapshot / "typeshed")]
    runs = {}
    for name, config, source in (("original", ROOT, SOURCE), ("probe", CONFIG, PROBE)):
        command = [*common, "--project", str(config), str(source)]
        process = subprocess.run(command, cwd=ROOT, env=env, encoding="utf-8",
                                 capture_output=True, timeout=180)
        assert process.returncode in (0, 1) and not process.stderr, (sha, name, process.stderr)
        payload = json.loads(process.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1
        runs[name] = {"command": command, "cwd": str(ROOT), "exit_code": process.returncode,
                      "diagnostics": payload["generalDiagnostics"]}
    cached = json.loads((SWEEPS / sha / "spark.json").read_text(encoding="utf-8-sig"))
    expected = [item for item in cached["generalDiagnostics"]
                if os.path.normcase(item["file"]) == os.path.normcase(str(SOURCE))]
    actual = runs["original"]["diagnostics"]
    missing = Counter(map(key, expected)) - Counter(map(key, actual))
    extra = Counter(map(key, actual)) - Counter(map(key, expected))
    by_marker = {
        marker: [item for item in runs["probe"]["diagnostics"]
                 if item["range"]["start"]["line"] + 1 == line]
        for marker, line in markers.items()
    }
    new = sha in ("361c8ffc3", "2981f9f1c")
    for ident, record in records.items():
        hits = [item for item in actual
                if item["range"]["start"] == {"line": record["line"] - 1, "character": record["col"] - 1}
                and item.get("message") == record["new"]]
        assert len(hits) == int(new), (sha, ident, hits)
    for marker in ("original_shape", "invalid_computed"):
        assert sum(item.get("rule") == "reportArgumentType" for item in by_marker[marker]) == int(new), (sha, marker)
    assert sum(item.get("rule") == "reportArgumentType" for item in by_marker["invalid_existing_receiver"]) == 1
    assert not any(item["severity"] == "error" for marker in ("typed_control", "literal_control")
                   for item in by_marker[marker]), (sha, by_marker)
    assert any('is "str"' in item["message"] for item in by_marker["loop_type"])
    receiver = "Series[Any]" if new else "Any"
    assert any(f'is "{receiver}"' in item["message"] for item in by_marker["receiver_type"])
    output["builds"][sha] = {
        **runs, "cached_only_count": sum(missing.values()), "selected_only_count": sum(extra.values()),
        "cached_only": list(missing.elements()), "selected_only": list(extra.elements()), "by_marker": by_marker,
    }
    print(sha, "original matches cached", not missing and not extra,
          "new loop error", new, flush=True)

assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == output["source_sha256"]
assert hashlib.sha256(PROBE.read_bytes()).hexdigest() == output["probe_sha256"]
(HERE / "spark-corr-remaining-replay.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
