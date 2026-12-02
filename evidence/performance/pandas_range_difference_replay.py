import json
import subprocess
import sys
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
runtime = json.loads((FILES / "pandas-range-difference-runtime.json").read_text(encoding="utf-8"))
records = [item["record"] for item in runtime["matches"] if item["record"]["kind"] == "added"]
assert len(records) == 22


def key(file, start, end, rule, message):
    if rule == "reportIndexIssue" and message.splitlines()[0] == '"__getitem__" method not defined on type "int"':
        name = "int subscript"
    elif rule == "reportAttributeAccessIssue" and 'for class "ndarray[Any, Unknown]"' in message:
        name = message.splitlines()[0]
    elif (
        rule == "reportArgumentType"
        and 'in function "len"' in message
        and '"int" is incompatible with protocol "Sized"' in message
    ):
        name = "len"
    else:
        return None
    return file.casefold(), start["line"], start["character"], end["line"], end["character"], rule, name


expected = {
    key(
        record["file"],
        {"line": record["start"]["line"] - 1, "character": record["start"]["character"] - 1},
        {"line": record["end"]["line"] - 1, "character": record["end"]["character"] - 1},
        record["new_rule"],
        record["new_message"],
    )
    for record in records
}
assert len(expected) == 22 and None not in expected
results = []
cross_swaps = (
    ("d4b91d37b", "d4b91d37b"),
    ("d4b91d37b", "824f8ab0b"),
    ("824f8ab0b", "d4b91d37b"),
    ("824f8ab0b", "824f8ab0b"),
    ("2981f9f1c", "2981f9f1c"),
)
history = tuple(
    (sha, sha) for sha in ("a28cce407", "361c8ffc3", "a07bbdeae", "e8c4d19d3", "d4b91d37b")
)
for analyzer, typeshed in (history if "--history" in sys.argv else cross_swaps):
    module = SNAPSHOTS / analyzer / r"out\packages\pyright-internal\src\pyright.js"
    command = [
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
        str(ROOT / r"pandas\core\indexes\range.py"),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{analyzer}/{typeshed}: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [
        diagnostic
        for diagnostic in diagnostics
        if key(
            diagnostic["file"],
            diagnostic["range"]["start"],
            diagnostic["range"]["end"],
            diagnostic.get("rule"),
            diagnostic["message"],
        ) in expected
    ]
    assert len({key(
        d["file"], d["range"]["start"], d["range"]["end"], d.get("rule"), d["message"]
    ) for d in matched}) == len(matched)
    results.append({"analyzer": analyzer, "typeshed": typeshed, "command": command, "matched": matched})
    print(f"{analyzer}/{typeshed}: {len(matched)}/{len(expected)} target diagnostics", flush=True)

if "--history" not in sys.argv:
    assert len(results[-1]["matched"]) == len(expected)
output = FILES / (
    "pandas-range-difference-history.json" if "--history" in sys.argv else "pandas-range-difference-replay.json"
)
output.write_text(
    json.dumps({"target_count": len(expected), "results": results}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print("saved:", output)
