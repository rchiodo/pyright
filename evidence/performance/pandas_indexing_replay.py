import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\pandas")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
RUNTIME = Path(__file__).with_name(sys.argv[1] if len(sys.argv) > 1 else "pandas-indexing-runtime.json")
OUT = Path(__file__).with_name(sys.argv[2] if len(sys.argv) > 2 else "pandas-indexing-replay.json")


def key(file, start, end, rule, message):
    if rule == "reportOperatorIssue" and "CmpKey" in message:
        match = re.match(r'Operator "(<|<=|>=|>)"', message)
        if not match:
            return None
        name = f"version-comparison:{match[1]}"
    elif rule == "reportOperatorIssue" and 'Operator "&"' in message and "Self@NDFrame" in message:
        name = "ndframe-and"
    elif rule == "reportOperatorIssue" and '"timedelta"' in message:
        match = re.match(r'Operator "(>|<=)"', message)
        if not match:
            return None
        name = f"timedelta-comparison:{match[1]}"
    elif (
        rule == "reportReturnType"
        and 'return type "Scalar"' in message
        and ("NaTType" in message or "NAType" in message)
    ):
        name = "return-scalar:" + ("NaTType" if "NaTType" in message else "NAType")
    elif rule == "reportCallIssue" and message.splitlines()[0] == 'No overloads for "round" match the provided arguments':
        name = "round call"
    elif rule == "reportCallIssue" and message.splitlines()[0] == 'No overloads for "join" match the provided arguments':
        name = "join call"
    elif rule == "reportCallIssue" and message.splitlines()[0] == 'No overloads for "astype" match the provided arguments':
        name = "astype call"
    elif (
        rule == "reportCallIssue"
        and message.splitlines()[0] == 'No overloads for "maybe_convert_objects" match the provided arguments'
    ):
        name = "maybe_convert_objects call"
    elif (
        rule == "reportArgumentType"
        and 'parameter "objects" of type "NDArray[object_]"' in message
        and "ExtensionArray" in message
    ):
        name = "maybe_convert_objects argument"
    elif (
        rule == "reportArgumentType"
        and 'Argument of type "ArrowDtype"' in message
        and 'parameter "dtype" of type "DTypeLike"' in message
        and 'in function "astype"' in message
    ):
        name = "astype-arrow-dtype"
    elif (
        rule == "reportArgumentType"
        and 'parameter "other" of type "ndarray[Unknown, Unknown] | int"' in message
        and 'in function "_addsub_int_array_or_scalar"' in message
    ):
        name = "period-integer-array"
    elif (
        rule == "reportArgumentType"
        and 'Argument of type "property" cannot be assigned to parameter "docstrings"' in message
        and 'in function "doc"' in message
    ):
        name = "doc property argument"
    elif (
        rule == "reportArgumentType"
        and 'parameter "axes" of type "list[Index]"' in message
        and "ndarray[Any, Unknown]" in message
    ):
        name = "axes argument"
    elif (
        rule == "reportArgumentType"
        and 'parameter "other" of type "Index | Sequence[Index]"' in message
        and 'in function "append"' in message
        and "ndarray[Any, Unknown]" in message
    ):
        name = "append-index-argument"
    elif (
        rule == "reportArgumentType"
        and 'parameter "subset" of type "Subset | None"' in message
        and 'in function "hide"' in message
        and "ndarray[Any, Unknown]" in message
    ):
        name = "hide-index-subset"
    elif (
        rule == "reportAttributeAccessIssue"
        and message.startswith('Cannot assign to attribute "_axes" for class ')
    ):
        name = "assign axes"
    elif (
        rule == "reportArgumentType"
        and "ndarray[Any, Unknown]" in message
        and any(f'of type "{target}"' in message for target in ("Index", "TimedeltaIndex"))
    ):
        name = "argument"
    elif rule == "reportArgumentType" and 'of type "_OrderableT@Interval"' in message:
        match = re.search(r'parameter "(left|right)"', message)
        if not match:
            return None
        name = f"interval-{match[1]}"
    elif (
        rule == "reportArgumentType"
        and 'parameter "labels" of type "list[ndarray[Unknown, Unknown]]"' in message
        and "FrozenList" in message
    ):
        name = "labels"
    elif rule == "reportReturnType" and "ndarray[Any, Unknown]" in message:
        name = "return-index-array"
    elif rule == "reportReturnType" and 'return type "int"' in message and "intp" in message:
        name = "return-intp"
    elif rule == "reportAttributeAccessIssue":
        match = re.search(
            r'Cannot (access|assign to) attribute "([^"]+)" for class "(ndarray\[Any, Unknown\]|NDArray\[Any\]|DatetimeIndex|RangeIndex|Index\*?|DatetimeArray|TimedeltaArray|PeriodArray)"',
            message,
        )
        if not match:
            return None
        name = f"{match[1]}:{match[2]}:{match[3]}"
    else:
        return None
    return (
        file.casefold(),
        start["line"],
        start["character"],
        end["line"],
        end["character"],
        rule,
        name,
    )


runtime = json.loads(RUNTIME.read_text(encoding="utf-8"))
records = [item["record"] for item in runtime["matches"]]
removed_records = [item["record"] for item in runtime.get("removed_matches", [])]
expected = {
    key(record["file"], record["start"], record["end"], record["new_rule"], record["new_message"])
    for record in records
}
assert len(expected) == len(records) and None not in expected
files = sorted({record["file"] for record in records})
slots = {
    (record["file"], record["start"]["line"], record["start"]["character"],
     record["end"]["line"], record["end"]["character"])
    for record in records + removed_records
}
pairs = [
    ("d4b91d37b", "d4b91d37b"),
    ("d4b91d37b", "824f8ab0b"),
    ("824f8ab0b", "d4b91d37b"),
    ("824f8ab0b", "824f8ab0b"),
    ("2981f9f1c", "2981f9f1c"),
]
if "--release" in sys.argv[3:]:
    pairs = [("a28cce407", "a28cce407")]
elif "--history" in sys.argv[3:]:
    pairs = [
        (sha, sha) for sha in ("a28cce407", "361c8ffc3", "a07bbdeae", "e8c4d19d3", "d4b91d37b")
    ]
elif "--early-history" in sys.argv[3:]:
    pairs = [
        (sha, sha) for sha in ("a28cce407", "0653de232", "67b5c9489", "7104312c0", "361c8ffc3")
    ]
elif "--property-swap" in sys.argv[3:]:
    pairs = [
        ("a28cce407", "a28cce407"),
        ("a28cce407", "0653de232"),
        ("0653de232", "a28cce407"),
        ("0653de232", "0653de232"),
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
        *files,
    ]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{analyzer}/{typeshed} failed: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = []
    same_span = []
    for item in diagnostics:
        start = {name: value + 1 for name, value in item["range"]["start"].items()}
        end = {name: value + 1 for name, value in item["range"]["end"].items()}
        file = item["file"].casefold()
        if key(file, start, end, item.get("rule"), item["message"]) in expected:
            matched.append(item)
        if (file, start["line"], start["character"], end["line"], end["character"]) in slots:
            same_span.append(item)
    print(f"{analyzer}/{typeshed}: {len(matched)}/{len(expected)} target diagnostics", flush=True)
    results.append(
        {"analyzer": analyzer, "typeshed": typeshed, "matched": matched, "same_span": same_span}
    )

OUT.write_text(
    json.dumps({"target_count": len(expected), "results": results}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(f"Saved {OUT}")
