import ast
import copy
import hashlib
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import numpy as np


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = FILES / "tensorflow-2.5-array_ops.py"
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")
text = SOURCE.read_text(encoding="utf-8")
tree = ast.parse(text, filename=str(SOURCE))
assert any(
    isinstance(node, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == "newaxis" for target in node.targets)
    and isinstance(node.value, ast.Constant)
    and node.value.value is None
    for node in tree.body
)
assert 'ops.Tensor._override_operator("__getitem__", _slice_helper)' in text
helper = copy.deepcopy(
    next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_slice_helper")
)
helper.decorator_list = []
module = ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[]))
observed = {}


@contextmanager
def name_scope(*args, **kwargs):
    yield "probe"


def stack(values):
    return SimpleNamespace(dtype="int32", values=list(values))


def strided_slice(tensor, begin, end, strides, **kwargs):
    observed.update(
        {
            "begin": begin.values,
            "end": end.values,
            "strides": strides.values,
            "new_axis_mask": kwargs["new_axis_mask"],
            "ellipsis_mask": kwargs["ellipsis_mask"],
        }
    )
    return "accepted"


ops = SimpleNamespace(
    convert_to_tensor=lambda tensor: tensor,
    _numpy_style_slicing=False,
    Tensor=type("Tensor", (), {}),
    name_scope=name_scope,
)
namespace = {
    "ops": ops,
    "np": np,
    "dtypes": SimpleNamespace(bool="bool", int32="int32", int64="int64"),
    "_BaseSlice": slice,
    "newaxis": None,
    "stack": stack,
    "strided_slice": strided_slice,
}
exec(compile(module, str(SOURCE), "exec"), namespace)
assert namespace["_slice_helper"](object(), (None, Ellipsis)) == "accepted"
assert observed == {
    "begin": [0, 0],
    "end": [0, 0],
    "strides": [1, 1],
    "new_axis_mask": 1,
    "ellipsis_mask": 2,
}

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
record = next(
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["file"].endswith(r"\tensorflow\image_processing.py")
    and item["start"]["line"] == 184
    and item["kind"] == "changed"
)
results = []
for sha, version in (("a28cce407", "old"), ("2981f9f1c", "new")):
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
        record["file"],
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    found = [
        item
        for item in json.loads(run.stdout)["generalDiagnostics"]
        if item["file"].casefold() == record["file"]
        and item["range"]["start"]["line"] + 1 == record["start"]["line"]
        and item["range"]["start"]["character"] + 1 == record["start"]["character"]
        and item.get("rule") == record[f"{version}_rule"]
        and item["message"] == record[f"{version}_message"]
    ]
    assert len(found) == 1, (sha, found)
    results.append({"snapshot": sha, "matched": found})
    print(sha, "matched:", len(found), flush=True)

output = FILES / "homeassistant-tensorflow-slice-probe.json"
output.write_text(
    json.dumps(
        {
            "record": record,
            "results": results,
            "source_url": (
                "https://raw.githubusercontent.com/tensorflow/tensorflow/v2.5.0/"
                "tensorflow/python/ops/array_ops.py"
            ),
            "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
            "observed_slice_masks": observed,
            "limitation": (
                "TensorFlow 2.5 was absent from the benchmark environment. The original "
                "Python slicing helper was executed with tensor conversion and the final "
                "strided-slice operation stubbed; this is not TensorFlow inference."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("TensorFlow 2.5 slicing helper accepts (None, Ellipsis); masks:", observed)
print("saved:", output)
