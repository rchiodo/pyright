import json
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
RELEVANT = Path(
    r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804"
    r"\files\classify\relevant.txt"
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


def record_key(record):
    return (
        record["file"].casefold(),
        record["start"]["line"],
        record["start"]["character"],
        record["end"]["line"],
        record["end"]["character"],
        record["old_rule"],
        record["old_message"],
    )


audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["kind"] == "removed"
    and 'Cannot access attribute "pop" for class "MappingProxyType' in item["old_message"]
]
expected = {record_key(record) for record in records}
assert len(expected) == 4
paths = sorted({Path(record["file"]) for record in records})
assert len(paths) == 4
first_key = next(key for key in expected if r"\components\button\__init__.py" in key[0])
first_path = next(path for path in paths if str(path).casefold() == first_key[0])
shas = ["a28cce407"] + [line[:9] for line in RELEVANT.read_text(encoding="utf-8").splitlines()]
cache = {}


def diagnostics(sha, inputs):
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
        *(str(path) for path in inputs),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    return json.loads(run.stdout)["generalDiagnostics"]


def has_first_warning(sha):
    if sha not in cache:
        matched = [item for item in diagnostics(sha, [first_path]) if diagnostic_key(item) == first_key]
        assert len(matched) <= 1
        cache[sha] = {"present": bool(matched), "matched": matched}
        print(sha, "button warning:", bool(matched), flush=True)
    return cache[sha]["present"]


low = 0
high = len(shas) - 1
assert has_first_warning(shas[low]) and not has_first_warning(shas[high])
while high - low > 1:
    middle = (low + high) // 2
    if has_first_warning(shas[middle]):
        low = middle
    else:
        high = middle

commit = shas[high]
parent = subprocess.run(
    ["git", "-C", str(SNAPSHOTS.parent.parent), "rev-parse", f"{commit}^"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
).stdout.strip()[:9]
assert (SNAPSHOTS / parent / r"out\packages\pyright-internal\src\pyright.js").exists()
assert has_first_warning(parent) and not has_first_warning(commit)

results = []
target_spans = {key[:5] for key in expected}
for sha in dict.fromkeys(["a28cce407", parent, commit, "2981f9f1c"]):
    found = diagnostics(sha, paths)
    matched = [item for item in found if diagnostic_key(item) in expected]
    same_span = [item for item in found if diagnostic_key(item)[:5] in target_spans]
    should_match = sha in {"a28cce407", parent}
    assert {diagnostic_key(item) for item in matched} == (expected if should_match else set())
    if not should_match:
        assert not same_span
    results.append({"snapshot": sha, "matched": matched, "same_span": same_span})
    print(sha, "all files matched:", len(matched), flush=True)

runtime = json.loads((FILES / "homeassistant-instance-dict-runtime.json").read_text(encoding="utf-8"))
assert len(runtime["results"]) == 4 and all(item["cache_removed"] for item in runtime["results"])
result = {
    "candidate_commit": commit,
    "immediate_parent": parent,
    "previous_tested_snapshot": shas[low],
    "tested": cache,
    "benchmark_records": records,
    "results": results,
    "limitation": "Bisection samples snapshots and does not prove monotonicity.",
}
output = FILES / "homeassistant-instance-dict-replay.json"
output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved:", output)
