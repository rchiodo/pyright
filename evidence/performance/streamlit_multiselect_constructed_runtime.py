import ast
import hashlib
import json
import subprocess
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\streamlit")
target = ROOT / "lib" / "streamlit" / "elements" / "widgets" / "multiselect.py"
witness = HERE / "streamlit_multiselect_callable_witness.py"
source = target.read_text(encoding="utf-8")
tree = ast.parse(source, filename=str(target))
klass = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "MultiSelectMixin")
implementations = [
    node for node in klass.body
    if isinstance(node, ast.FunctionDef) and node.name == "multiselect"
    and not (len(node.body) == 1 and isinstance(node.body[0], ast.Expr)
             and isinstance(node.body[0].value, ast.Constant) and node.body[0].value.value is Ellipsis)
]
assert len(implementations) == 1
implementation = implementations[0]
implementation.decorator_list = []
future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
module = ast.fix_missing_locations(ast.Module(body=[future, implementation], type_ignores=[]))
namespace = {"_DEFAULT_SELECT_ALL": 1000, "get_script_run_ctx": lambda: None}
exec(compile(module, str(target), "exec"), namespace)
Mixin = type("MultiSelectMixin", (), {"multiselect": namespace["multiselect"]})

test_tree = ast.parse(witness.read_text(encoding="utf-8"), filename=str(witness))
selected = [
    node for node in test_tree.body
    if (isinstance(node, ast.ClassDef) and node.name == "RetainingWidget")
    or (isinstance(node, ast.FunctionDef) and node.name == "mutate_retained_options")
]
assert len(selected) == 2
test_module = ast.fix_missing_locations(ast.Module(body=[future, *selected], type_ignores=[]))
test_namespace = {"MultiSelectMixin": Mixin}
exec(compile(test_module, str(witness), "exec"), test_namespace)
widget = test_namespace["RetainingWidget"]()
captured = []
original = widget._multiselect


def track(*args, **kwargs):
    values = original(*args, **kwargs)
    captured.append({"accept_new_options": kwargs["accept_new_options"], "options_are_result": kwargs["options"] is values})
    return values


widget._multiselect = track
try:
    test_namespace["mutate_retained_options"](widget)
except Exception as error:
    failure = {"type": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("Constructed mutation consumer unexpectedly succeeded")
assert failure["type"] == "TypeError" and captured == [{"accept_new_options": False, "options_are_result": True}]
result = {
    "execution": (
        "Original multiselect method body compiled from source with decorator removed; "
        "script context is faked and the constructed RetainingWidget returns its input list. "
        "This is not a real Streamlit session or evidence that the built-in widget aliases options."
    ),
    "source": str(target), "source_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
    "witness": str(witness), "witness_sha256": hashlib.sha256(witness.read_bytes()).hexdigest(),
    "fixture_revision": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
    "fixture_status": subprocess.check_output(["git", "-C", str(ROOT), "--no-pager", "status", "--short"], text=True),
    "forwarded": captured, "consumer_failure": failure,
}
path = HERE / "streamlit-multiselect-constructed-runtime.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("saved", path, failure)
