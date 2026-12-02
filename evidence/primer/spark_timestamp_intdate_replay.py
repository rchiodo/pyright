from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp")
project = root / r"base\projects\spark"
source = project / r"python\pyspark\sql\streaming\state.py"
venv = project.parent / "_spark_venv"
snapshots = root / r"bis\packages\snap"
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
probe = here / "spark_timestamp_intdate_probe.py"
overlay = here / "spark_timestamp_intdate_overlay.js"
runtime = json.loads((here / "spark-timestamp-intdate-runtime.json").read_text(encoding="utf-8"))
prior = json.loads((here / "spark-state-independent-static.json").read_text(encoding="utf-8"))
assert runtime["probe_sha256"] == hashlib.sha256(probe.read_bytes()).hexdigest()
assert runtime["source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
assert runtime["ordinary"]["type"] == "int" and runtime["artificial"]["type"] == "float"
assert runtime["artificial"]["consumer_error"].startswith("AttributeError:")
source_lines = len(source.read_text(encoding="utf-8").splitlines())
probe_lines = probe.read_text(encoding="utf-8").splitlines()
invalid_line = source_lines + 1 + next(
    index for index, line in enumerate(probe_lines, 1) if 'setTimeoutTimestamp("invalid")' in line
) - 1
env = dict(os.environ)
env.update(
    VIRTUAL_ENV=str(venv),
    PATH=str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    NODE_OPTIONS="--max-old-space-size=8192",
    PYTHONIOENCODING="utf-8",
    PYTHONDONTWRITEBYTECODE="1",
)
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)


def signature(diagnostic):
    return json.dumps(
        {name: diagnostic[name] for name in ("file", "severity", "message", "rule", "range") if name in diagnostic},
        sort_keys=True,
    )


result = {
    "record": 3499,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "probe": str(probe),
    "probe_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
    "overlay": str(overlay),
    "overlay_sha256": hashlib.sha256(overlay.read_bytes()).hexdigest(),
    "runtime": str(here / "spark-timestamp-intdate-runtime.json"),
    "prior_original": str(here / "spark-state-independent-static.json"),
    "builds": {},
    "limitations": [
        "The int subclass deliberately spoofs __class__ through an Any-typed __getattribute__ override.",
        "6ecfcaf52 is source-equivalent in analyzer/typeshed code, not the unbuilt exact parent; build-input equivalence is unproven.",
        "The single-file source replay is compared with the available prior original selected-file capture.",
    ],
}
for sha in ("a28cce407", "6ecfcaf52", "d95fe63b7", "2981f9f1c"):
    snapshot = snapshots / sha
    expression = (
        f"require({json.dumps(str(overlay))})"
        f"({json.dumps(str(snapshot))},{json.dumps(str(source))},{json.dumps(str(probe))})"
    )
    command = [
        str(node), "-e", expression, "--", "--outputjson",
        "--typeshedpath", str(snapshot / "typeshed"), "--project", str(project), str(source),
    ]
    completed = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=180)
    assert completed.returncode in (0, 1), (sha, completed.returncode, completed.stderr)
    assert re.fullmatch(r"OVERLAY_READS [1-9]\d*", completed.stderr.strip()), completed.stderr
    output = json.loads(completed.stdout)
    assert output["summary"]["filesAnalyzed"] == 1
    originals = [d for d in output["generalDiagnostics"] if d["range"]["start"]["line"] + 1 <= source_lines]
    added = [d for d in output["generalDiagnostics"] if d["range"]["start"]["line"] + 1 > source_lines]
    baseline = prior["runs"][sha]["original"]["diagnostics"]
    assert Counter(map(signature, originals)) == Counter(map(signature, baseline)), (sha, originals, baseline)
    errors = [d for d in added if d["severity"] == "error"]
    assert len(errors) == 1, (sha, errors)
    assert errors[0]["rule"] == "reportArgumentType" and errors[0]["range"]["start"]["line"] + 1 == invalid_line
    old_error = [
        d for d in originals
        if d["rule"] == "reportAssignmentType" and d["range"]["start"]["line"] + 1 == 225
    ]
    assert len(old_error) == int(sha in ("a28cce407", "6ecfcaf52")), (sha, old_error)
    result["builds"][sha] = {
        "command": command,
        "cwd": str(project),
        "exit_code": completed.returncode,
        "stderr": completed.stderr,
        "original_diagnostics_match_prior": True,
        "original_assignment_errors": old_error,
        "probe_diagnostics": added,
    }

output_path = here / "spark-timestamp-intdate-replay.json"
output_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Compared accepted subclass and invalid-string control on four revisions:", output_path)
