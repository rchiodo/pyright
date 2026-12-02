import json
import re
import subprocess
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\pandas")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"pandas\tests\indexes\datetimes\test_setops.py"
RUNTIME = Path(__file__).with_name("pandas-datetime-runtime.json")
OUT = Path(__file__).with_name("pandas-datetime-replay.json")


def key(start, end, rule, message):
    if "ndarray[Any, Unknown]" not in message:
        return None
    if rule == "reportArgumentType" and 'of type "Index"' in message:
        name = "argument"
    elif rule == "reportAttributeAccessIssue":
        match = re.search(
            r'Cannot access attribute "([^"]+)" for class "ndarray\[Any, Unknown\]"',
            message,
        )
        if not match:
            return None
        name = match[1]
    else:
        return None
    return start["line"], start["character"], end["line"], end["character"], rule, name


runtime = json.loads(RUNTIME.read_text(encoding="utf-8"))
records = [item["record"] for item in runtime["matches"]]
expected = {
    key(record["start"], record["end"], record["new_rule"], record["new_message"])
    for record in records
}
assert len(expected) == 40 and None not in expected

pairs = [
    ("d4b91d37b", "d4b91d37b"),
    ("d4b91d37b", "824f8ab0b"),
    ("824f8ab0b", "d4b91d37b"),
    ("824f8ab0b", "824f8ab0b"),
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
    matched = []
    for item in diagnostics:
        start = {name: value + 1 for name, value in item["range"]["start"].items()}
        end = {name: value + 1 for name, value in item["range"]["end"].items()}
        if key(start, end, item.get("rule"), item["message"]) in expected:
            matched.append(item)
    print(f"{analyzer}/{typeshed}: {len(matched)}/{len(expected)} target diagnostics", flush=True)
    results.append({"analyzer": analyzer, "typeshed": typeshed, "matched": matched})

OUT.write_text(
    json.dumps({"target_count": len(expected), "results": results}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(f"Saved {OUT}")
