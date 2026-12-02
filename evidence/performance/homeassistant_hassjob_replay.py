import json
import subprocess
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
probe = FILES / "homeassistant_hassjob_import_probe.py"
original = ROOT / r"homeassistant\helpers\service.py"
results = []
for sha, typeshed_sha in (
    ("a28cce407", "a28cce407"),
    ("a28cce407", "2981f9f1c"),
    ("2981f9f1c", "a28cce407"),
    ("2981f9f1c", "2981f9f1c"),
):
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
        str(SNAPSHOTS / typeshed_sha / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(original),
        str(probe),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    output = json.loads(run.stdout)
    selected = [
        diagnostic
        for diagnostic in output["generalDiagnostics"]
        if diagnostic["file"].casefold() == str(probe).casefold()
        or (
            diagnostic["file"].casefold() == str(original).casefold()
            and diagnostic["range"]["start"]["line"] == 1069
        )
    ]
    assert selected, sha
    results.append({"snapshot": sha, "typeshed": typeshed_sha, "command": command, "diagnostics": selected})
    print(sha, typeshed_sha)
    for diagnostic in selected:
        print(
            Path(diagnostic["file"]).name,
            diagnostic["range"]["start"]["line"] + 1,
            diagnostic["severity"],
            diagnostic["message"].splitlines()[0],
        )
    original_diagnostics = [
        diagnostic for diagnostic in selected
        if diagnostic["file"].casefold() == str(original).casefold()
    ]
    assert len(original_diagnostics) == (2 if sha == "a28cce407" else 0)
    probe_messages = [
        diagnostic["message"] for diagnostic in selected
        if diagnostic["file"].casefold() == str(probe).casefold()
    ]
    assert 'Type of "getattr(entity, func)" is "Any"' in probe_messages
    expected_job = "HassJob[..., _T@partial]" if sha == "a28cce407" else "HassJob[..., Unknown]"
    assert f'Type of "job" is "{expected_job}"' in probe_messages
    assert 'Type of "job" is "HassJob[..., int]"' in probe_messages
    assert any('Argument of type "HassJob[..., int]"' in message for message in probe_messages)
output = FILES / "homeassistant-hassjob-replay.json"
output.write_text(json.dumps({"results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
print("saved:", output)
