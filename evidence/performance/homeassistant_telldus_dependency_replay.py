import ast
import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = FILES / r"tellduslive-source-v0.10.12\molobrakos-tellduslive-6359c77"
ARCHIVE = FILES / "tellduslive-v0.10.12.tar.gz"
INPUT = ROOT / r"homeassistant\components\tellduslive\__init__.py"

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["kind"] == "removed"
    and item["file"].endswith(r"\tellduslive\__init__.py")
    and item["start"]["line"] == 69
]
assert len(records) == 1
record = records[0]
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
        str(INPUT),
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
                "import importlib.util; s=importlib.util.find_spec('tellduslive'); "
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
            assert Path(origin) == SOURCE / "tellduslive.py"
        run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        if run.returncode not in (0, 1):
            raise RuntimeError(f"{sha}, source={source_available}: {run.stderr}")
        diagnostics = json.loads(run.stdout)["generalDiagnostics"]
        matches = [
            item
            for item in diagnostics
            if item["file"].casefold() == record["file"]
            and item["range"]["start"]["line"] + 1 == record["start"]["line"]
            and item["range"]["start"]["character"] + 1 == record["start"]["character"]
            and item["range"]["end"]["line"] + 1 == record["end"]["line"]
            and item["range"]["end"]["character"] + 1 == record["end"]["character"]
            and item.get("rule") == record["old_rule"]
            and item["message"] == record["old_message"]
        ]
        should_match = sha == "a28cce407" and not source_available
        assert len(matches) == int(should_match)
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

tree = ast.parse((SOURCE / "tellduslive.py").read_text(encoding="utf-8"))
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Session")
prop = copy.deepcopy(
    next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "is_authorized")
)
module = ast.Module(
    body=[ast.ClassDef(name="Session", bases=[], keywords=[], body=[prop], decorator_list=[])],
    type_ignores=[],
)
ast.fix_missing_locations(module)
namespace = {}
exec(compile(module, str(SOURCE / "tellduslive.py"), "exec"), namespace)
instance = namespace["Session"]()
observed = []
for authorized in (False, True):
    instance._session = SimpleNamespace(authorized=authorized)
    observed.append(instance.is_authorized)
assert observed == [False, True]

output = FILES / "homeassistant-telldus-dependency-replay.json"
output.write_text(
    json.dumps(
        {
            "source": "https://github.com/molobrakos/tellduslive/tree/v0.10.12",
            "source_commit": "c8f286167d5693bdb11f8ba522136b1e1e1b4e52",
            "archive_sha256": hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
            "benchmark_record": record,
            "results": results,
            "property_runtime_values": observed,
            "limitation": (
                "The dependency source was used only for static analysis. The original "
                "property was exercised with a stubbed backing session; this is not a full "
                "dependency installation, authenticated session, or integration test. "
                "The configured package feed returned 404 for release metadata."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("saved:", output)
