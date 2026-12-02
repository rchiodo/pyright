import json
import subprocess
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\pandas")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"pandas\tests\copy_view\test_replace.py"
RUNTIME = Path(__file__).with_name("pandas-categorical-runtime.json")
OUT = Path(__file__).with_name("pandas-categorical-replay.json")

runtime = json.loads(RUNTIME.read_text(encoding="utf-8"))
records = [item["record"] for item in runtime["matches"]]
assert len(records) == 48
expected = {
    (
        record["start"]["line"],
        record["start"]["character"],
        record["end"]["line"],
        record["end"]["character"],
        record["new_rule"],
        record["new_message"].splitlines()[0],
    )
    for record in records
}
assert len(expected) == 48

results = []
for analyzer in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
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
        str(SNAPSHOTS / analyzer / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(SOURCE),
    ]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{analyzer} failed: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = []
    for item in diagnostics:
        start = item["range"]["start"]
        end = item["range"]["end"]
        key = (
            start["line"] + 1,
            start["character"] + 1,
            end["line"] + 1,
            end["character"] + 1,
            item.get("rule"),
            item["message"].splitlines()[0],
        )
        if key in expected:
            matched.append(item)
    print(f"{analyzer}: {len(matched)}/{len(expected)} target diagnostics", flush=True)
    results.append({"analyzer": analyzer, "matched": matched})

OUT.write_text(
    json.dumps({"target_count": len(expected), "results": results}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(f"Saved {OUT}")
