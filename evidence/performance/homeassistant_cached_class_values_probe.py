import ast
import copy
import hashlib
import inspect
import json
import platform
from importlib.metadata import version
from pathlib import Path

from propcache import cached_property


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
TARGETS = {
    (r"components\hue\v1\sensor_base.py", 171): ("bool", True, False),
    (r"components\moehlenhoff_alpha2\climate.py", 42): ("float | None", 0.1, 0.2),
    (r"components\script\__init__.py", 543): ("str | None", "base", None),
    (r"components\zoneminder\switch.py", 62): ("str | None", "base", "mdi:record-rec"),
}
prior = json.loads((FILES / "homeassistant-cached-property-refinements.json").read_text(encoding="utf-8"))
ledger = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
project_records = ledger["projects"]["homeassistant"]["records"]

results = []
static_blocks = ["from __future__ import annotations", "", "from typing import Any", "", "from propcache import cached_property", ""]
for index, ((relative, line), (return_annotation, base_value, expected)) in enumerate(TARGETS.items()):
    matches = [
        match for match in prior["matches"]
        if match["record"]["file"].endswith("\\homeassistant\\" + relative.casefold())
        and match["record"]["start"]["line"] == line
    ]
    assert len(matches) == 1
    match = matches[0]
    record = match["record"]
    live = [
        item for item in project_records
        if all(item[key] == record[key] for key in ("file", "start", "end", "old_message", "new_message"))
    ]
    assert len(live) == 1 and live[0]["verdict"] == "verified message refinement"
    assert not live[0]["pairing_ambiguous"]

    base_path = Path(match["base_source"])
    base_class, member = match["base_property"].split(".")
    base_module = ast.parse(base_path.read_text(encoding="utf-8"), filename=str(base_path))
    owner = next(node for node in base_module.body if isinstance(node, ast.ClassDef) and node.name == base_class)
    method = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == member)
    assert method.lineno == match["base_line"]
    assert ast.unparse(method.returns) == return_annotation
    assert [ast.unparse(decorator) for decorator in method.decorator_list] == ["cached_property"]

    child_path = ROOT / "homeassistant" / relative
    child_module = ast.parse(child_path.read_text(encoding="utf-8"), filename=str(child_path))
    owners = [
        (node, statement)
        for node in ast.walk(child_module)
        if isinstance(node, ast.ClassDef)
        for statement in node.body
        if isinstance(statement, ast.Assign) and statement.lineno == line
    ]
    assert len(owners) == 1
    child_owner, assignment = owners[0]
    assert len(assignment.targets) == 1 and ast.unparse(assignment.targets[0]) == member
    assert ast.literal_eval(assignment.value) == expected

    base_name, child_name = f"Base{index}", f"Child{index}"
    extracted = ast.Module(
        body=[
            ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
            ast.ClassDef(name=base_name, bases=[], keywords=[], body=[copy.deepcopy(method)], decorator_list=[]),
            ast.ClassDef(
                name=child_name,
                bases=[ast.Name(id=base_name, ctx=ast.Load())],
                keywords=[],
                body=[copy.deepcopy(assignment)],
                decorator_list=[],
            ),
        ],
        type_ignores=[],
    )
    ast.fix_missing_locations(extracted)
    namespace = {"cached_property": cached_property, "__name__": "extracted_homeassistant"}
    exec(compile(extracted, str(child_path), "exec"), namespace)
    base_type, child_type = namespace[base_name], namespace[child_name]
    descriptor = inspect.getattr_static(base_type, member)
    assert isinstance(descriptor, cached_property) and not hasattr(descriptor, "__set__")
    assert inspect.getattr_static(child_type, member) == expected
    base = base_type()
    setattr(base, f"_attr_{member}", base_value)
    assert getattr(base, member) == base_value
    child = child_type()
    actual = getattr(child, member)
    assert type(actual) is type(expected) and actual == expected
    assert member not in vars(child)
    assert expected is None or (
        return_annotation == "bool" and type(expected) is bool
        or return_annotation == "float | None" and type(expected) is float
        or return_annotation == "str | None" and type(expected) is str
    )

    extra_attributes = [f"    _attr_{member}: {return_annotation}"]
    if member == "icon":
        extra_attributes.append("    entity_description: Any")
    static_blocks.extend(
        [
            f"class {base_name}:",
            *extra_attributes,
            *["    " + text if text else "" for text in ast.unparse(method).splitlines()],
            "",
            f"class {child_name}({base_name}):",
            f"    {ast.unparse(assignment)}",
            "",
            f"reveal_type({child_name}().{member})",
            "",
        ]
    )
    results.append(
        {
            "record": live[0],
            "source": str(child_path),
            "source_line": line,
            "source_sha256": hashlib.sha256(child_path.read_bytes()).hexdigest(),
            "child_class": child_owner.name,
            "base_property": match["base_property"],
            "base_source": str(base_path),
            "base_line": method.lineno,
            "base_sha256": hashlib.sha256(base_path.read_bytes()).hexdigest(),
            "return_annotation": return_annotation,
            "base_value": base_value,
            "child_value": actual,
            "descriptor_has_setter": False,
            "child_access_populated_descriptor_cache": False,
        }
    )
    print(f"{relative}:{line}: {match['base_property']} -> {actual!r}")

assert len(results) == 4
static_source = "\n".join(static_blocks)
(FILES / "homeassistant_cached_class_values_static.py").write_text(static_source, encoding="utf-8")
output = {
    "python": platform.python_version(),
    "propcache": version("propcache"),
    "project_pin": "0.2.1",
    "descriptor": f"{cached_property.__module__}.{cached_property.__qualname__}",
    "results": results,
    "limitation": (
        "Original property methods and subclass assignments were extracted into synthetic classes; "
        "this is not an integration test. The benchmark environment uses propcache 0.5.4, "
        "whereas this Home Assistant checkout pins 0.2.1. The conclusion applies to these "
        "four fixed class values and their declared base return types on instance access. "
        "The subclass class attributes are values, not the base class's descriptor."
    ),
}
(FILES / "homeassistant-cached-class-values-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("saved runtime observations and a static probe")
