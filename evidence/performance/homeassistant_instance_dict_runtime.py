import ast
import copy
import json
import random
from collections import deque
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\homeassistant")
CASES = (
    (r"homeassistant\components\button\__init__.py", "ButtonEntity", "__set_state", 121),
    (r"homeassistant\components\camera\__init__.py", "Camera", "async_update_token", 796),
    (
        r"homeassistant\components\homekit_controller\entity.py",
        "HomeKitEntity",
        "_async_clear_property_cache",
        82,
    ),
    (r"homeassistant\components\notify\__init__.py", "NotifyEntity", "__set_state", 148),
)

results = []
for relative, class_name, method_name, line in CASES:
    path = ROOT / relative
    source = path.read_text(encoding="utf-8")
    assert "self.__dict__.pop(" in source.splitlines()[line - 1]
    tree = ast.parse(source, filename=str(path))
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    method = copy.deepcopy(
        next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == method_name)
    )
    method.decorator_list = []
    extracted = ast.Module(
        body=[ast.ClassDef(name=class_name, bases=[], keywords=[], body=[method], decorator_list=[])],
        type_ignores=[],
    )
    ast.fix_missing_locations(extracted)
    namespace = {"_RND": random.Random(42)}
    exec(compile(extracted, str(path), "exec"), namespace)
    instance = namespace[class_name]()
    assert isinstance(instance.__dict__, dict)

    if class_name == "Camera":
        instance.access_tokens = deque(maxlen=2)
        instance.__dict__["entity_picture"] = "cached"
        instance.async_update_token()
        assert "entity_picture" not in instance.__dict__ and len(instance.access_tokens) == 1
    elif class_name == "HomeKitEntity":
        instance.__dict__.update({"cached_a": 1, "cached_b": 2})
        instance._async_clear_property_cache(("cached_a", "cached_b", "missing"))
        assert "cached_a" not in instance.__dict__ and "cached_b" not in instance.__dict__
    else:
        instance.__dict__["state"] = "cached"
        getattr(instance, f"_{class_name}__set_state")("updated")
        field = "last_pressed_isoformat" if class_name == "ButtonEntity" else "last_notified_isoformat"
        assert "state" not in instance.__dict__
        assert instance.__dict__[f"_{class_name}__{field}"] == "updated"

    results.append(
        {
            "file": str(path),
            "line": line,
            "class": class_name,
            "method": method_name,
            "instance_dictionary_type": type(instance.__dict__).__name__,
            "cache_removed": True,
        }
    )
    print(class_name, method_name, "cache removal succeeded")

output = Path(__file__).with_name("homeassistant-instance-dict-runtime.json")
output.write_text(
    json.dumps(
        {
            "results": results,
            "limitation": (
                "The four original method bodies were extracted with their decorators and "
                "inheritance removed, then run on representative instances. This is not a "
                "full Home Assistant integration run."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("saved:", output)
