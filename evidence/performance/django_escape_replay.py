import json
import subprocess
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\django")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"django\core\management\commands\makemessages.py"
OUT = Path(__file__).with_name("django-escape-replay.json")
pairs = [
    ("b2df5a4fc", "b2df5a4fc"),
    ("b2df5a4fc", "3fa4803aa"),
    ("3fa4803aa", "b2df5a4fc"),
    ("3fa4803aa", "3fa4803aa"),
    ("2981f9f1c", "2981f9f1c"),
]
results = []
for analyzer, typeshed in pairs:
    module = SNAPSHOTS / analyzer / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    cmd = [
        str(NODE),
        "-e",
        f"require({json.dumps(str(module))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(ROOT),
        "--typeshedpath",
        str(SNAPSHOTS / typeshed / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(SOURCE),
    ]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{analyzer}/{typeshed} failed: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [
        item
        for item in diagnostics
        if item["range"]["start"]["line"] + 1 == 139
        and "escape" in item["message"]
        and item.get("rule") in {"reportCallIssue", "reportArgumentType"}
    ]
    print(f"{analyzer}/{typeshed}: {[item['rule'] for item in matched]}", flush=True)
    results.append({"analyzer": analyzer, "typeshed": typeshed, "matched": matched})

OUT.write_text(json.dumps({"results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"Saved {OUT}")
