import __future__
import ast
import copy
import json
import sys
from enum import IntFlag
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(r"Q:\perfbench\projects\homeassistant")


def extract_class(relative, name, members, namespace, bases=()):
    path = ROOT / relative
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name)
    if members is None:
        node = copy.deepcopy(owner)
    else:
        body = []
        for member in members:
            method = copy.deepcopy(
                next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == member)
            )
            method.decorator_list = []
            body.append(method)
        node = ast.ClassDef(
            name=name,
            bases=[ast.Name(id=base, ctx=ast.Load()) for base in bases],
            keywords=[],
            body=body,
            decorator_list=[],
        )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(path), "exec", flags=__future__.annotations.compiler_flag), namespace)
    return namespace[name]


def extract_function(relative, name, namespace):
    path = ROOT / relative
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    node = copy.deepcopy(
        next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
    )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(path), "exec", flags=__future__.annotations.compiler_flag), namespace)
    return namespace[name]


fan_path = r"homeassistant\components\fan\__init__.py"
fan_flags = extract_class(fan_path, "FanEntityFeature", None, {"IntFlag": IntFlag})
fan_module = SimpleNamespace(
    DOMAIN="fan",
    ATTR_DIRECTION="direction",
    ATTR_PRESET_MODE="preset_mode",
    ATTR_PRESET_MODES="preset_modes",
)
fan_methods = extract_class(
    fan_path,
    "FanEntity",
    ("capability_attributes", "state_attributes"),
    {
        "FanEntityFeature": fan_flags,
        "ATTR_PRESET_MODE": fan_module.ATTR_PRESET_MODE,
        "ATTR_PRESET_MODES": fan_module.ATTR_PRESET_MODES,
    },
)
alexa = extract_class(
    r"homeassistant\components\alexa\capabilities.py",
    "AlexaModeController",
    ("get_property",),
    {"fan": fan_module},
)


def alexa_case(mode, modes):
    fan = fan_methods()
    fan.supported_features = fan_flags.PRESET_MODE
    fan.preset_mode = mode
    fan.preset_modes = modes
    attributes = fan.state_attributes() | fan.capability_attributes()
    instance = alexa()
    instance.instance = "fan.preset_mode"
    instance.entity = SimpleNamespace(attributes=attributes)
    return attributes, instance


missing_attrs, invalid_controller = alexa_case(None, None)
try:
    invalid_controller.get_property("mode")
except TypeError as error:
    assert "NoneType" in str(error)
    missing_error = str(error)
else:
    raise AssertionError("Expected the optional preset_modes value to cause a TypeError")
valid_attrs, valid_controller = alexa_case("eco", ["eco"])
assert valid_controller.get_property("mode") == "preset_mode.eco"

universal = extract_class(
    r"homeassistant\components\universal\media_player.py",
    "UniversalMediaPlayer",
    ("_child_attr", "_override_or_child_attr", "assumed_state", "volume_level"),
    {"ATTR_ASSUMED_STATE": "assumed_state", "ATTR_MEDIA_VOLUME_LEVEL": "volume_level"},
)
player = universal()
player._attrs = {}
player._child_state = None
assert player.assumed_state() is None
assert player.volume_level() is None
player._child_state = SimpleNamespace(attributes={"assumed_state": True, "volume_level": "0.5"})
assert player.assumed_state() is True
assert player.volume_level() == 0.5

percent_conv = extract_function(r"homeassistant\components\nexia\util.py", "percent_conv", {})


class StubBase:
    def __init__(self, *args, **kwargs):
        pass


nexia = extract_class(
    r"homeassistant\components\nexia\number.py",
    "NexiaFanSpeedEntity",
    ("__init__",),
    {"StubBase": StubBase, "percent_conv": percent_conv},
    bases=("StubBase",),
)
thermostat = SimpleNamespace(thermostat_id="device")
nexia_cases = []
for bounds in ((0.0, 1.0), (0.25, 0.75), (-0.5, 1.5)):
    instance = nexia(None, thermostat, bounds)
    actual = (instance._attr_native_min_value, instance._attr_native_max_value)
    assert all(isinstance(value, float) for value in actual)
    nexia_cases.append({"input": bounds, "result": actual})

output = Path(__file__).with_name("homeassistant-remaining-runtime.json")
output.write_text(
    json.dumps(
        {
            "alexa_none_attributes": missing_attrs,
            "alexa_none_error": missing_error,
            "alexa_valid_attributes": valid_attrs,
            "universal_no_child": {"assumed_state": None, "volume_level": None},
            "universal_present_child": {"assumed_state": True, "volume_level": 0.5},
            "nexia_cases": nexia_cases,
            "limitation": (
                "Original methods and the fan flag definition were extracted; parent classes, "
                "integration dependencies, and Home Assistant initialization were stubbed."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("Alexa optional preset_modes can raise:", missing_error)
print("Universal media player: no child yields None, populated child yields True and 0.5")
print("Nexia typed float bounds:", len(nexia_cases), "cases")
print("saved:", output)
