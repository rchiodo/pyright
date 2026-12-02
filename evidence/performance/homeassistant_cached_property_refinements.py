import ast
import json
from pathlib import Path


FILES = Path(__file__).parent
PROJECT = Path(r"Q:\perfbench\projects\homeassistant")
TARGETS = (
    (r"components\hue\v1\sensor_base.py", 171, "should_poll", r"helpers\entity.py", "Entity"),
    (
        r"components\moehlenhoff_alpha2\climate.py",
        42,
        "target_temperature_step",
        r"components\climate\__init__.py",
        "ClimateEntity",
    ),
    (r"components\script\__init__.py", 543, "icon", r"helpers\entity.py", "Entity"),
    (r"components\zoneminder\switch.py", 62, "icon", r"helpers\entity.py", "Entity"),
    (
        r"components\roborock\image.py",
        58,
        "image_last_updated",
        r"components\image\__init__.py",
        "ImageEntity",
    ),
    (r"components\synology_dsm\entity.py", 33, "unique_id", r"helpers\entity.py", "Entity"),
    (r"components\tikteck\light.py", 63, "hs_color", r"components\light\__init__.py", "LightEntity"),
    (r"components\tikteck\light.py", 64, "brightness", r"components\light\__init__.py", "LightEntity"),
    (
        r"components\vlc_telnet\media_player.py",
        94,
        "volume_level",
        r"components\media_player\__init__.py",
        "MediaPlayerEntity",
    ),
    (
        r"components\vodafone_station\device_tracker.py",
        64,
        "mac_address",
        r"components\device_tracker\config_entry.py",
        "ScannerEntity",
    ),
    (
        r"components\xiaomi_miio\humidifier.py",
        176,
        "available_modes",
        r"components\humidifier\__init__.py",
        "HumidifierEntity",
    ),
)


def class_member(path, class_name, member):
    module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    owner = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    return next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == member)


audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["homeassistant"]["records"]
matches = []
for relative_file, line, member, base_file, base_class in TARGETS:
    record = next(
        item
        for item in records
        if item["file"].endswith("\\homeassistant\\" + relative_file.casefold())
        and item["start"]["line"] == line
        and item["kind"] == "changed"
    )
    assert record["old_rule"] == record["new_rule"]

    source_path = PROJECT / "homeassistant" / relative_file
    source = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
    statement = next(
        node for node in ast.walk(source) if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.lineno == line
    )
    targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
    assert any(isinstance(target, ast.Name) and target.id == member for target in targets)

    base_path = PROJECT / "homeassistant" / base_file
    base_member = class_member(base_path, base_class, member)
    assert any(isinstance(dec, ast.Name) and dec.id == "cached_property" for dec in base_member.decorator_list)
    assert base_member.returns is not None
    parameterized = f"cached_property[{ast.unparse(base_member.returns)}]"

    old = record["old_message"]
    new = record["new_message"]
    if 'declared type "cached_property"' in old:
        assert old.replace('declared type "cached_property"', f'declared type "{parameterized}"') == new
        assert f'not assignable to "{parameterized}"' in old
        difference = "The old message already included the parameterized type in its detail."
    else:
        assert old.replace('base type "cached_property"', f'base type "{parameterized}"') == new
        difference = "The base property return annotation matches the added type parameter."

    matches.append(
        {
            "record": record,
            "source": str(source_path),
            "base_property": f"{base_class}.{member}",
            "base_source": str(base_path),
            "base_line": base_member.lineno,
            "parameterized_type": parameterized,
            "difference": difference,
        }
    )
    print(f"{relative_file}:{line}: {base_class}.{member} -> {parameterized}")

assert len(matches) == 11
output = FILES / "homeassistant-cached-property-refinements.json"
output.write_text(
    json.dumps(
        {
            "count": len(matches),
            "matches": matches,
            "limitation": (
                "The change adds an accurate cached_property type to an existing diagnostic; "
                "the correctness of the underlying override or assignment diagnostic was not reviewed."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("saved:", output)
