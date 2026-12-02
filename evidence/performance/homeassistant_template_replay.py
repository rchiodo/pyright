import ast
import copy
import json
import subprocess
from pathlib import Path
from types import CodeType

from jinja2.sandbox import ImmutableSandboxedEnvironment


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
SOURCE = ROOT / r"homeassistant\helpers\template.py"
PROBE = FILES / "homeassistant_template_probe.py"


def methods(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    owner = next(
        node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TemplateEnvironment"
    )
    return [node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "compile"]


original = methods(SOURCE)
probe = methods(PROBE)
assert len(original) == len(probe) == 3
assert [ast.dump(node, include_attributes=False) for node in original[:2]] == [
    ast.dump(node, include_attributes=False) for node in probe[:2]
]

implementation = copy.deepcopy(original[2])
module = ast.Module(
    body=[
        ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
        ast.ClassDef(
            name="TemplateEnvironment",
            bases=[ast.Name(id="ImmutableSandboxedEnvironment", ctx=ast.Load())],
            keywords=[],
            body=[implementation],
            decorator_list=[],
        ),
    ],
    type_ignores=[],
)
ast.fix_missing_locations(module)
namespace = {"ImmutableSandboxedEnvironment": ImmutableSandboxedEnvironment}
exec(compile(module, str(SOURCE), "exec"), namespace)
environment = namespace["TemplateEnvironment"]()
environment.template_cache = {}
runtime = {
    "omitted_raw": type(environment.compile("{{ 1 }}")).__name__,
    "raw_false": type(environment.compile("{{ 1 }}", raw=False)).__name__,
    "raw_true": type(environment.compile("{{ 1 }}", raw=True)).__name__,
    "named_template": type(environment.compile("{{ 1 }}", name="demo")).__name__,
}
assert runtime == {
    "omitted_raw": CodeType.__name__,
    "raw_false": CodeType.__name__,
    "raw_true": "str",
    "named_template": CodeType.__name__,
}
assert environment.compile("{{ 1 }}", raw=True).upper()

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record
    for record in audit["projects"]["homeassistant"]["records"]
    if record["kind"] == "removed"
    and record["file"].endswith(r"\helpers\template.py")
    and record["start"]["line"] == 3177
]
assert len(records) == 1
record = records[0]
results = []
for sha in ("a28cce407", "2981f9f1c"):
    snapshot = SNAPSHOTS / sha
    module_path = snapshot / r"out\packages\pyright-internal\src\pyright.js"
    command = [
        str(NODE),
        "-e",
        f"require({json.dumps(str(module_path))}).main()",
        "--",
        "--outputjson",
        "--project",
        str(ROOT),
        "--typeshedpath",
        str(snapshot / "typeshed"),
        "--pythonpath",
        str(PYTHON),
        str(SOURCE),
        str(PROBE),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = [
        item
        for item in diagnostics
        if item["file"].casefold() == record["file"]
        and item["range"]["start"]["line"] + 1 == record["start"]["line"]
        and item["range"]["start"]["character"] + 1 == record["start"]["character"]
        and item["range"]["end"]["line"] + 1 == record["end"]["line"]
        and item["range"]["end"]["character"] + 1 == record["end"]["character"]
        and item.get("rule") == record["old_rule"]
        and item["message"] == record["old_message"]
    ]
    assert len(matched) == int(sha == "a28cce407")
    probe_diagnostics = [item for item in diagnostics if Path(item["file"]).samefile(PROBE)]
    information = {item["message"] for item in probe_diagnostics if item["severity"] == "information"}
    assert information == {
        'Type of "value" is "Unknown"',
        'Type of "env.compile("{{ 1 }}")" is "CodeType"',
        'Type of "env.compile("{{ 1 }}", raw=False)" is "CodeType"',
        'Type of "env.compile("{{ 1 }}", raw=True)" is "str"',
    }
    errors = [item for item in probe_diagnostics if item["severity"] == "error"]
    assert len(errors) == int(sha == "a28cce407")
    if errors:
        assert errors[0].get("rule") == "reportOverlappingOverload"
    results.append({"snapshot": sha, "matched": matched, "probe_diagnostics": probe_diagnostics})
    print(sha, "original overlap warnings:", len(matched))

output = FILES / "homeassistant-template-replay.json"
output.write_text(
    json.dumps(
        {
            "benchmark_record": record,
            "runtime": runtime,
            "results": results,
            "typing_reference": "https://typing.python.org/en/latest/spec/overload.html",
            "limitation": (
                "The original compile implementation was extracted into a minimal class with "
                "the real Jinja sandbox base. This does not initialize a full Home Assistant "
                "TemplateEnvironment or test all Jinja inputs."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("saved:", output)
