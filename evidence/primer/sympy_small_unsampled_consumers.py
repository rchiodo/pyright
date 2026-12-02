import copy
import json
import os
import subprocess
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\series\tests\test_series.py"
VENV = ROOT.parent / "_sympy_venv"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PREFIX = (
    "from typing import assert_type; from sympy.core.expr import Expr as ProbeExpr; "
    "probe = x*Subs(Derivative(TestF(x), x), x, 0); assert_type(probe, ProbeExpr); "
    "reveal_type(probe.free_symbols); probe.missing_probe_method(); "
)
env = dict(os.environ)
env.update(
    VIRTUAL_ENV=str(VENV),
    PATH=str(VENV / "Scripts") + os.pathsep + os.environ["PATH"],
    NODE_OPTIONS="--max-old-space-size=8192",
    PYTHONIOENCODING="utf-8",
)
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def key(d):
    return json.dumps(
        {name: d[name] for name in ("file", "severity", "message", "rule", "range") if name in d},
        sort_keys=True,
        ensure_ascii=False,
    )


output = {}
for sha in ("bd343ad2a", "b57fefae2"):
    snapshot = SNAPSHOTS / sha
    overlay = HERE / "sympy_small_unsampled_overlay.js"
    expression = (
        f"require({json.dumps(str(overlay))})"
        f"({json.dumps(str(snapshot))}, {json.dumps(str(SOURCE))}, \"series_consumer\")"
    )
    command = [
        str(NODE), "-e", expression, "--", "--outputjson", "--project", str(ROOT),
        "--typeshedpath", str(snapshot / "typeshed"), "--pythonpath", str(VENV / "Scripts" / "python.exe"),
        str(SOURCE),
    ]
    process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=180)
    assert process.returncode in (0, 1) and "Instrumented series_consumer" in process.stderr
    payload = json.loads(process.stdout)
    original = json.loads((HERE / f"sympy-small-unsampled-series-{sha}.json").read_text(encoding="utf-8"))
    old = Counter(key(d) for d in original["generalDiagnostics"] if d["severity"] != "information")
    ordinary = []
    probes = []
    for diagnostic in payload["generalDiagnostics"]:
        item = copy.deepcopy(diagnostic)
        if item["file"].casefold() == str(SOURCE).casefold() and item["range"]["start"]["line"] == 159:
            if item["range"]["start"]["character"] < 4 + len(PREFIX):
                probes.append(item)
                continue
            for endpoint in ("start", "end"):
                if item["range"][endpoint]["line"] == 159:
                    item["range"][endpoint]["character"] -= len(PREFIX)
        if item["severity"] != "information":
            ordinary.append(item)
    new = Counter(map(key, ordinary))
    raw = HERE / f"sympy-small-unsampled-series-consumer-{sha}.json"
    raw.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    output[sha] = {
        "command": command,
        "stderr": process.stderr,
        "ordinary_diagnostic_multiset_matches": old == new,
        "baseline_only": [json.loads(d) for d in (old - new).elements()],
        "overlay_only": [json.loads(d) for d in (new - old).elements()],
        "probe_diagnostics": probes,
        "raw": str(raw),
    }
    print(sha, "ordinary matches", old == new, "probes", [(d.get("rule"), d["message"]) for d in probes], flush=True)

target = HERE / "sympy-small-unsampled-series-consumer-summary.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
