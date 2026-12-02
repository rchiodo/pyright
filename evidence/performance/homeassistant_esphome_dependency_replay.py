import hashlib
import json
import os
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = FILES / r"aioesphomeapi-source-v28\esphome-aioesphomeapi-d6884a1"
ARCHIVE = FILES / "aioesphomeapi-v28.0.0.tar.gz"
INPUTS = [
    ROOT / r"homeassistant\components\esphome\climate.py",
    ROOT / r"homeassistant\components\esphome\number.py",
]


def record_key(record):
    return (
        record["file"].casefold(),
        record["start"]["line"],
        record["start"]["character"],
        record["end"]["line"],
        record["end"]["character"],
        record["new_rule"],
        record["new_message"],
    )


def diagnostic_key(diagnostic):
    start = diagnostic["range"]["start"]
    end = diagnostic["range"]["end"]
    return (
        diagnostic["file"].casefold(),
        start["line"] + 1,
        start["character"] + 1,
        end["line"] + 1,
        end["character"] + 1,
        diagnostic.get("rule"),
        diagnostic["message"],
    )


audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record
    for record in audit["projects"]["homeassistant"]["records"]
    if record["kind"] == "added"
    and "\\homeassistant\\components\\esphome\\" in record["file"]
    and record["start"]["line"] in {139, 149, 54}
]
expected = {record_key(record) for record in records}
assert len(expected) == 3
assert (SOURCE / "aioesphomeapi" / "py.typed").is_file()

results = []
for sha in ("a28cce407", "2981f9f1c"):
    snapshot = SNAPSHOTS / sha
    module = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE),
        "-e",
        f"require({json.dumps(str(module))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(ROOT),
        "--typeshedpath",
        str(snapshot / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        *(str(path) for path in INPUTS),
    ]
    for source_available in (False, True):
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        if source_available:
            env["PYTHONPATH"] = str(SOURCE)
        probe = subprocess.run(
            [
                str(PYTHON),
                "-c",
                "import importlib.util; s=importlib.util.find_spec('aioesphomeapi'); "
                "print(s.origin if s else 'not found')",
            ],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        origin = probe.stdout.strip()
        assert (origin != "not found") == source_available
        if source_available:
            assert Path(origin) == SOURCE / "aioesphomeapi" / "__init__.py"
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        if run.returncode not in (0, 1):
            raise RuntimeError(f"{sha}, source={source_available}: {run.stderr}")
        diagnostics = json.loads(run.stdout)["generalDiagnostics"]
        matches = [diagnostic for diagnostic in diagnostics if diagnostic_key(diagnostic) in expected]
        should_match = sha == "2981f9f1c" and not source_available
        assert {diagnostic_key(diagnostic) for diagnostic in matches} == (expected if should_match else set())
        results.append(
            {
                "snapshot": sha,
                "source_on_pythonpath": source_available,
                "python_import_origin": origin,
                "diagnostic_count": len(diagnostics),
                "matched": matches,
            }
        )
        print(sha, "source:", source_available, "matched:", len(matches), flush=True)

result = {
    "source": "https://github.com/esphome/aioesphomeapi/tree/v28.0.0",
    "source_commit": "d6884a1facc84aea44eff2cf9b789502cfd889d3",
    "archive_sha256": hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
    "target_count": len(expected),
    "benchmark_records": records,
    "results": results,
    "limitation": (
        "The benchmark environment did not contain aioesphomeapi. The pinned source was made "
        "available only for static analysis through PYTHONPATH; this is not a full dependency "
        "installation or a runtime test. The configured package feed returned 404 for the "
        "release metadata of both the Linux wheel and source distribution."
    ),
}
output = FILES / "homeassistant-esphome-dependency-replay.json"
output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved:", output)
