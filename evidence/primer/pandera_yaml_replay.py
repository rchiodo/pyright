import json
import os
from pathlib import Path
import subprocess


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\pandera")
source = project / "tests" / "io" / "test_serdes_minimal.py"
probe = state / "pandera_yaml_probe.py"
snapshots = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
venv = project.parent / "_pandera_venv"
environment = dict(os.environ)
environment.update(
    {
        "VIRTUAL_ENV": str(venv),
        "PATH": str(venv / "Scripts") + os.pathsep + os.environ["PATH"],
        "NODE_OPTIONS": "--max-old-space-size=8192",
        "PYTHONIOENCODING": "utf-8",
    }
)
environment.pop("PYTHONHOME", None)
outputs = {}
for sha in ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c"):
    snapshot = snapshots / sha
    entry = snapshot / "out" / "packages" / "pyright-internal" / "src" / "pyright.js"
    outputs[sha] = {}
    for mode, target in (("original", source), ("overlay", source), ("probe", probe)):
        script = (
            f"require({json.dumps(str(state / 'pandera_yaml_overlay.js'))})"
            f"({json.dumps(str(snapshot))}, {json.dumps(str(source))})"
            if mode == "overlay"
            else f"require({json.dumps(str(entry))}).main()"
        )
        command = [str(node), "-e", script, "--", "--outputjson",
                   "--typeshedpath", str(snapshot / "typeshed"), str(target)]
        result = subprocess.run(command, cwd=project, env=environment, capture_output=True, encoding="utf-8")
        if result.returncode not in (0, 1):
            raise RuntimeError(f"{sha} {mode} failed ({result.returncode}): {result.stderr}")
        if mode == "overlay":
            assert "Instrumented Pandera YAML calls in memory" in result.stderr, result.stderr
        else:
            assert not result.stderr, (sha, mode, result.stderr)
        payload = json.loads(result.stdout)
        assert payload["summary"]["filesAnalyzed"] == 1, (sha, mode, payload["summary"])
        output = state / f"pandera-yaml-{mode}-{sha}.json"
        output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        outputs[sha][mode] = {"command": command, "returncode": result.returncode, "stderr": result.stderr}
        print(sha, mode, payload["summary"], flush=True)
(state / "pandera-yaml-replay-commands.json").write_text(json.dumps(outputs, indent=2) + "\n", encoding="utf-8")
