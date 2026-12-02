import ast
import copy
import hashlib
import inspect
import json
import platform
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

from propcache import cached_property


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
PRIOR = json.loads((FILES / "homeassistant-cached-property-refinements.json").read_text(encoding="utf-8"))
LEDGER = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
CASES = (
    (r"components\roborock\image.py", 58, "ImageEntity", "image_last_updated", "datetime"),
    (r"components\synology_dsm\entity.py", 33, "Entity", "unique_id", "str"),
    (r"components\vodafone_station\device_tracker.py", 64, "ScannerEntity", "mac_address", "str"),
    (r"components\xiaomi_miio\humidifier.py", 176, "HumidifierEntity", "available_modes", "list[str]"),
)


def load_case(relative, line, base_class, member, annotation):
    matches = [
        match for match in PRIOR["matches"]
        if match["record"]["file"].endswith("\\homeassistant\\" + relative.casefold())
        and match["record"]["start"]["line"] == line
    ]
    assert len(matches) == 1
    match = matches[0]
    record = match["record"]
    live = [
        item for item in LEDGER["projects"]["homeassistant"]["records"]
        if all(item[key] == record[key] for key in ("file", "start", "end", "old_message", "new_message"))
    ]
    assert len(live) == 1 and live[0]["verdict"] == "verified message refinement"
    assert not live[0]["pairing_ambiguous"]

    source = ROOT / "homeassistant" / relative
    module = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    owners = [
        (node, statement)
        for node in ast.walk(module)
        if isinstance(node, ast.ClassDef)
        for statement in node.body
        if isinstance(statement, ast.AnnAssign) and statement.lineno == line
    ]
    assert len(owners) == 1
    owner, declaration = owners[0]
    assert ast.unparse(declaration.target) == member
    assert ast.unparse(declaration.annotation) == annotation and declaration.value is None
    initializer = next(
        node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "__init__"
    )

    base_path = Path(match["base_source"])
    assert match["base_property"] == f"{base_class}.{member}"
    base_module = ast.parse(base_path.read_text(encoding="utf-8"), filename=str(base_path))
    base_owner = next(
        node for node in base_module.body if isinstance(node, ast.ClassDef) and node.name == base_class
    )
    method = next(
        node for node in base_owner.body if isinstance(node, ast.FunctionDef) and node.name == member
    )
    assert method.lineno == match["base_line"]
    assert [ast.unparse(decorator) for decorator in method.decorator_list] == ["cached_property"]
    return {
        "record": live[0],
        "source": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "child_class": owner.name,
        "base_source": str(base_path),
        "base_sha256": hashlib.sha256(base_path.read_bytes()).hexdigest(),
        "base_property": match["base_property"],
        "base_return": ast.unparse(method.returns),
        "child_annotation": annotation,
        "base_class": base_class,
        "member": member,
        "method": method,
        "declaration": declaration,
        "initializer": initializer,
    }


cases = [load_case(*case) for case in CASES]
assert [item["child_class"] for item in cases] == [
    "RoborockMap", "SynologyDSMBaseEntity", "VodafoneStationTracker", "XiaomiAirHumidifier"
]
assert [item["base_return"] for item in cases] == ["datetime | None", "str | None", "str | None", "list[str] | None"]


class StubCoordinator:
    def __init__(self, coordinator):
        self.coordinator = coordinator


class StubRoborock:
    def __init__(self, unique_id, coordinator):
        self.unique_id = unique_id
        self.coordinator = coordinator

    def _create_image(self, starting_map):
        return starting_map


class StubXiaomi:
    def __init__(self, device, entry, unique_id, coordinator):
        self._model = device.model
        self.coordinator = coordinator
        self._attributes = {}

    def _extract_value_from_attribute(self, data, name):
        return getattr(data, name)


class HomeAssistantError(Exception):
    pass


def build(case, other_base, environment):
    namespace = {"__name__": "extracted_homeassistant", "cached_property": cached_property, **environment}
    module = ast.Module(
        body=[
            ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
            ast.ClassDef(
                name=case["base_class"], bases=[], keywords=[],
                body=[copy.deepcopy(case["method"])], decorator_list=[]
            ),
            ast.ClassDef(
                name=case["child_class"],
                bases=[
                    ast.Name(id=other_base, ctx=ast.Load()),
                    ast.Name(id=case["base_class"], ctx=ast.Load()),
                ],
                keywords=[],
                body=[copy.deepcopy(case["declaration"]), copy.deepcopy(case["initializer"])],
                decorator_list=[],
            ),
        ],
        type_ignores=[],
    )
    ast.fix_missing_locations(module)
    exec(compile(module, case["source"], "exec"), namespace)
    base_type, child_type = namespace[case["base_class"]], namespace[case["child_class"]]
    assert isinstance(inspect.getattr_static(base_type, case["member"]), cached_property)
    assert case["member"] not in child_type.__dict__
    return base_type, child_type


stamp = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
factory = lambda *args, **kwargs: SimpleNamespace()
image_base, image_class = build(
    cases[0], "RoborockCoordinatedEntityV1",
    {
        "RoborockCoordinatedEntityV1": StubRoborock,
        "ColorsPalette": factory,
        "Sizes": factory,
        "ImageConfig": factory,
        "RoborockMapDataParser": factory,
        "dt_util": SimpleNamespace(utcnow=lambda: stamp),
        "HomeAssistantError": HomeAssistantError,
        "EntityCategory": SimpleNamespace(DIAGNOSTIC="diagnostic"),
    },
)
image_base.__init__ = lambda self, hass: setattr(self, "hass", hass)
image = image_class("id", SimpleNamespace(hass=object()), 1, b"map", "name", [])
assert image.image_last_updated == stamp and type(image.image_last_updated) is datetime

_, synology_class = build(
    cases[1], "StubCoordinator",
    {"StubCoordinator": StubCoordinator, "DeviceInfo": lambda **kwargs: kwargs, "DOMAIN": "synology_dsm"},
)
api = SimpleNamespace(
    information=SimpleNamespace(serial="SN123", model="model", version_string="1"),
    network=SimpleNamespace(hostname="nas"), config_url="https://example.invalid"
)
description = SimpleNamespace(api_key="disks", key="disk1")
synology = synology_class(api, object(), description)
assert synology.unique_id == "SN123_disks:disk1" and type(synology.unique_id) is str

_, tracker_class = build(cases[2], "StubCoordinator", {"StubCoordinator": StubCoordinator})
device_info = SimpleNamespace(device=SimpleNamespace(mac="aa:bb:cc:dd:ee:ff", name="device"))
tracker = tracker_class(object(), device_info)
assert tracker.mac_address == "aa:bb:cc:dd:ee:ff" and type(tracker.mac_address) is str

_, humidifier_class = build(
    cases[3], "StubXiaomi",
    {
        "StubXiaomi": StubXiaomi,
        "MODEL_AIRHUMIDIFIER_CA1": "zhimi.humidifier.ca1",
        "MODEL_AIRHUMIDIFIER_CB1": "zhimi.humidifier.cb1",
        "MODEL_AIRHUMIDIFIER_CA4": "zhimi.humidifier.ca4",
        "MODELS_HUMIDIFIER_MJJSQ": (),
        "AVAILABLE_MODES_CA1_CB1": ["Auto", "Silent"],
        "AVAILABLE_MODES_CA4": ["Auto"],
        "AVAILABLE_MODES_MJJSQ": ["Auto"],
        "AVAILABLE_MODES_OTHER": ["Auto"],
        "AVAILABLE_ATTRIBUTES": {
            "mode": "mode", "target_humidity": "target_humidity", "humidity": "humidity"
        },
        "ATTR_MODE": "mode",
        "ATTR_TARGET_HUMIDITY": "target_humidity",
        "ATTR_HUMIDITY": "humidity",
    },
)
data = SimpleNamespace(is_on=True, mode="Auto", target_humidity=50, humidity=45)
humidifier = humidifier_class(
    SimpleNamespace(model="zhimi.humidifier.ca1"), None, "id", SimpleNamespace(data=data)
)
assert humidifier.available_modes == ["Auto", "Silent"]
assert type(humidifier.available_modes) is list and all(type(value) is str for value in humidifier.available_modes)

values = [
    ("datetime", stamp.isoformat()),
    ("str", synology.unique_id),
    ("str", tracker.mac_address),
    ("list", humidifier.available_modes),
]
blocks = ["from __future__ import annotations", "", "from datetime import datetime", "", "from propcache import cached_property", ""]
for case in cases:
    blocks.extend([
        f"class {case['base_class']}:",
        f"    _attr_{case['member']}: {case['base_return']}",
    ])
    blocks.extend("    " + line if line else "" for line in ast.unparse(case["method"]).splitlines())
    blocks.extend([
        "",
        f"class {case['child_class']}({case['base_class']}):",
        f"    {ast.unparse(case['declaration'])}",
        "",
        f"reveal_type({case['child_class']}().{case['member']})",
        "",
    ])
(FILES / "homeassistant_cached_other_annotations_static.py").write_text("\n".join(blocks), encoding="utf-8")
for case, (observed_type, observed_value) in zip(cases, values, strict=True):
    case["observed_type"] = observed_type
    case["observed_value"] = observed_value
    del case["method"]
    del case["declaration"]
    del case["initializer"]

output = {
    "python": platform.python_version(),
    "propcache": version("propcache"),
    "project_pin": "0.2.1",
    "results": cases,
    "limitation": (
        "Original property methods, annotation-only declarations, and constructor bodies were "
        "extracted into synthetic classes with stubbed integration objects and parent initializers. "
        "The Xiaomi device modes and coordinator are synthetic, not a real device or original test. "
        "The Home Assistant cache-invalidation metaclass was not reconstructed, and each property "
        "was read only after initialization before any prior access. The benchmark uses propcache "
        "0.5.4; the checkout pins 0.2.1. The observations cover selected instance values, not "
        "class-level descriptor substitutability or every possible external input."
    ),
}
(FILES / "homeassistant-cached-other-annotations-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
for case in cases:
    print(case["base_property"], "->", repr(case["observed_value"]), case["observed_type"])
