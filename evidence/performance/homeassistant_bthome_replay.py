import json
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"homeassistant\components\bthome\__init__.py"
PROBE = FILES / "homeassistant_bthome_probe.py"
RELEVANT = Path(
    r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804"
    r"\files\classify\relevant.txt"
)
shas = ["a28cce407"] + [line[:9] for line in RELEVANT.read_text(encoding="utf-8").splitlines()]
cache = {}


def diagnostics(sha, source):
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
        str(source),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    return json.loads(run.stdout)["generalDiagnostics"]


def has_warning(sha):
    if sha not in cache:
        matched = [
            item
            for item in diagnostics(sha, SOURCE)
            if item["range"]["start"]["line"] + 1 == 138
            and item.get("rule") == "reportArgumentType"
            and 'Argument of type "set[Never]"' in item["message"]
        ]
        assert len(matched) <= 1
        cache[sha] = {"present": bool(matched), "matched": matched}
        print(sha, "original warning:", bool(matched), flush=True)
    return cache[sha]["present"]


low = 0
high = len(shas) - 1
assert not has_warning(shas[low]) and has_warning(shas[high])
while high - low > 1:
    middle = (low + high) // 2
    if has_warning(shas[middle]):
        high = middle
    else:
        low = middle

commit = shas[high]
parent = subprocess.run(
    ["git", "-C", str(SNAPSHOTS.parent.parent), "rev-parse", f"{commit}^"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
).stdout.strip()[:9]
if (SNAPSHOTS / parent / r"out\packages\pyright-internal\src\pyright.js").exists():
    has_warning(parent)

probe_results = {}
for sha in dict.fromkeys(["a28cce407", parent, commit, "2981f9f1c"]):
    if not (SNAPSHOTS / sha / r"out\packages\pyright-internal\src\pyright.js").exists():
        continue
    found = diagnostics(sha, PROBE)
    messages = [item["message"] for item in found]
    assert any('Type "set[int]"' in message for message in messages)
    probe_results[sha] = found
assert any('Type "set[Never]"' in item["message"] for item in probe_results["2981f9f1c"])
assert not any('Type "set[Never]"' in item["message"] for item in probe_results["a28cce407"])

runtime = subprocess.run(
    [str(PYTHON), str(PROBE)], capture_output=True, text=True, encoding="utf-8", check=True
)
assert runtime.stdout.splitlines() == ["['added']", "['added', 'button', 'dimmer']"]
result = {
    "candidate_commit": commit,
    "immediate_parent": parent,
    "previous_tested_snapshot": shas[low],
    "tested": cache,
    "probe_diagnostics": probe_results,
    "runtime_output": runtime.stdout.splitlines(),
    "limitation": (
        "Bisection samples snapshots and does not prove monotonicity. The runtime control "
        "reproduces the data/get/set expression with valid stored values and is not a full "
        "Home Assistant integration run."
    ),
}
output = FILES / "homeassistant-bthome-replay.json"
output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved:", output)
