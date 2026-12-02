import json
import subprocess
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"homeassistant\util\logging.py"
RELEVANT = Path(
    r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804"
    r"\files\classify\relevant.txt"
)
OUT = Path(__file__).with_name("homeassistant-coroutine-replay.json")
shas = ["a28cce407"] + [line[:9] for line in RELEVANT.read_text(encoding="utf-8").splitlines()]
cache = {}


def has_warning(sha):
    if sha in cache:
        return cache[sha]["present"]
    module = SNAPSHOTS / sha / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    cmd = [
        str(NODE),
        "-e",
        f"require({json.dumps(str(module))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(ROOT),
        "--typeshedpath",
        str(SNAPSHOTS / sha / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(SOURCE),
    ]
    run = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha} failed: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [
        item
        for item in diagnostics
        if item["range"]["start"]["line"] + 1 == 200
        and item.get("rule") == "reportAttributeAccessIssue"
        and 'attribute "__name__"' in item["message"]
    ]
    assert len(matched) <= 1
    cache[sha] = {"present": bool(matched), "matched": matched}
    print(f"{sha}: {bool(matched)}", flush=True)
    return bool(matched)


low = 0
high = shas.index("d4b91d37b")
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
    check=True,
).stdout.strip()[:9]
if (SNAPSHOTS / parent / "out" / "packages" / "pyright-internal" / "src" / "pyright.js").exists():
    has_warning(parent)

OUT.write_text(
    json.dumps(
        {
            "candidate_commit": commit,
            "immediate_parent": parent,
            "previous_tested_snapshot": shas[low],
            "tested": cache,
            "limitation": "Bisection samples snapshots and does not prove monotonicity.",
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Candidate transition: {parent} -> {commit}; saved {OUT}")
