import json
import os
from pathlib import Path
import subprocess


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\ibis")
venv = project.parent / "_ibis_venv"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
targets = {
    "original": [
        project / r"ibis\backends\sql\compilers\clickhouse.py",
        project / r"ibis\backends\sqlite\__init__.py",
        project / r"ibis\common\annotations.py",
        project / r"ibis\expr\types\relations.py",
        project / r"ibis\selectors.py",
    ],
    "probe": [here / "ibis_protocol_extra_probe.py"],
}
env = dict(os.environ)
env.update({
    "VIRTUAL_ENV": str(venv),
    "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
    "NODE_OPTIONS": "--max-old-space-size=8192",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONDONTWRITEBYTECODE": "1",
})
env.pop("PYTHONHOME", None)
env.pop("PYTHONPATH", None)
results = {}
for sha in ("a28cce407", "bcdd89225", "3c6d80ab9", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    results[sha] = {}
    for label, sources in targets.items():
        command = [
            str(node), "-e", f"require({json.dumps(str(entry))}).main()", "--",
            "--outputjson", "--typeshedpath", str(snapshot / "typeshed"),
            *(str(source) for source in sources),
        ]
        process = subprocess.run(command, cwd=project, env=env, capture_output=True, encoding="utf-8", timeout=900)
        assert process.returncode in (0, 1) and not process.stderr, (label, sha, process.returncode, process.stderr)
        output = json.loads(process.stdout)
        assert output["summary"]["filesAnalyzed"] == len(sources), (label, sha, output["summary"])
        output_name = f"ibis-protocol-extra-{label}-{sha}.json"
        (here / output_name).write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        results[sha][label] = {
            "command": command,
            "cwd": str(project),
            "exit_code": process.returncode,
            "summary": output["summary"],
            "output": output_name,
        }
        print(sha, label, output["summary"], flush=True)

(here / "ibis-protocol-extra-replay.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
