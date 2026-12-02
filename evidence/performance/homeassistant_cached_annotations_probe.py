import ast
import asyncio
import copy
import hashlib
import inspect
import json
import platform
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace

from propcache import cached_property


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
PRIOR = json.loads((FILES / "homeassistant-cached-property-refinements.json").read_text(encoding="utf-8"))
LEDGER = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
CASES = (
    (r"components\tikteck\light.py", 63, "LightEntity", "hs_color", "tuple[float, float]"),
    (r"components\tikteck\light.py", 64, "LightEntity", "brightness", "int"),
    (r"components\vlc_telnet\media_player.py", 94, "MediaPlayerEntity", "volume_level", "int"),
)


def class_member(path, class_name, member):
    module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    owner = next(node for node in module.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    return next(node for node in owner.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == member)


def get_case(relative, line, expected_class, member, annotation):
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

    base_path = Path(match["base_source"])
    assert match["base_property"] == f"{expected_class}.{member}"
    base_method = class_member(base_path, expected_class, member)
    assert base_method.lineno == match["base_line"]
    assert [ast.unparse(decorator) for decorator in base_method.decorator_list] == ["cached_property"]
    return {
        "record": live[0],
        "source": str(source),
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "child_class": owner.name,
        "base_source": str(base_path),
        "base_sha256": hashlib.sha256(base_path.read_bytes()).hexdigest(),
        "base_property": match["base_property"],
        "base_return": ast.unparse(base_method.returns),
        "child_annotation": annotation,
        "base_method": base_method,
        "declaration": declaration,
    }


cases = [get_case(*case) for case in CASES]
assert [item["child_class"] for item in cases] == ["TikteckLight", "TikteckLight", "VlcDevice"]
assert [item["base_return"] for item in cases] == [
    "tuple[float, float] | None", "int | None", "float | None"
]


def extracted_classes(base_name, base_methods, child_name, declarations, child_methods):
    module = ast.Module(
        body=[
            ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
            ast.ClassDef(
                name=base_name, bases=[], keywords=[],
                body=[copy.deepcopy(method) for method in base_methods], decorator_list=[]
            ),
            ast.ClassDef(
                name=child_name, bases=[ast.Name(id=base_name, ctx=ast.Load())], keywords=[],
                body=[copy.deepcopy(node) for node in (*declarations, *child_methods)], decorator_list=[]
            ),
        ],
        type_ignores=[],
    )
    ast.fix_missing_locations(module)
    return module


class Bulb:
    def __init__(self):
        self.connected = False

    def connect(self):
        self.connected = True
        return True


bulbs = []


def make_bulb(address, name, password):
    assert (address, name, password) == ("test-address", "Smart Light", "test-password")
    bulb = Bulb()
    bulbs.append(bulb)
    return bulb


tikteck_source = Path(cases[0]["source"])
tikteck_init = class_member(tikteck_source, "TikteckLight", "__init__")
namespace = {
    "__name__": "extracted_homeassistant_tikteck",
    "cached_property": cached_property,
    "tikteck": SimpleNamespace(tikteck=make_bulb),
}
module = extracted_classes(
    "LightEntity", [cases[0]["base_method"], cases[1]["base_method"]],
    "TikteckLight", [cases[0]["declaration"], cases[1]["declaration"]], [tikteck_init]
)
exec(compile(module, str(tikteck_source), "exec"), namespace)
light = namespace["TikteckLight"]({"address": "test-address", "name": "test-light", "password": "test-password"})
assert len(bulbs) == 1 and bulbs[0].connected and light.is_valid
assert light.hs_color == [0, 0] and type(light.hs_color) is list
assert light.brightness == 255 and type(light.brightness) is int
for member in ("hs_color", "brightness"):
    assert member not in namespace["TikteckLight"].__dict__
    assert isinstance(inspect.getattr_static(namespace["LightEntity"], member), cached_property)


class Logger:
    def debug(self, *args):
        pass


class Vlc:
    async def status(self):
        return SimpleNamespace(audio_volume=125, state="idle")

    async def info(self):
        return SimpleNamespace(data={"data": {}})


vlc_source = Path(cases[2]["source"])
update = copy.deepcopy(class_member(vlc_source, "VlcDevice", "async_update"))
assert [ast.unparse(decorator) for decorator in update.decorator_list] == ["catch_vlc_errors"]
update.decorator_list = []
vlc_module = ast.parse(vlc_source.read_text(encoding="utf-8"), filename=str(vlc_source))
get_str = next(node for node in vlc_module.body if isinstance(node, ast.FunctionDef) and node.name == "_get_str")
max_volume = next(
    node for node in vlc_module.body
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and ast.unparse(node.targets[0]) == "MAX_VOLUME"
)
assert ast.literal_eval(max_volume.value) == 500
namespace = {
    "__name__": "extracted_homeassistant_vlc",
    "cached_property": cached_property,
    "LOGGER": Logger(),
    "MAX_VOLUME": ast.literal_eval(max_volume.value),
    "MediaPlayerState": SimpleNamespace(IDLE="idle", PLAYING="playing", PAUSED="paused"),
}
module = extracted_classes(
    "MediaPlayerEntity", [cases[2]["base_method"]], "VlcDevice", [cases[2]["declaration"]], [update]
)
module.body.insert(1, copy.deepcopy(get_str))
ast.fix_missing_locations(module)
exec(compile(module, str(vlc_source), "exec"), namespace)
player = namespace["VlcDevice"]()
player.available = True
player.media_title = None
player._vlc = Vlc()
asyncio.run(player.async_update())
assert player._attr_state == "idle"
assert player.volume_level == 0.25 and type(player.volume_level) is float
assert "volume_level" not in namespace["VlcDevice"].__dict__
assert isinstance(inspect.getattr_static(namespace["MediaPlayerEntity"], "volume_level"), cached_property)

blocks = [
    "from __future__ import annotations",
    "",
    "from propcache import cached_property",
    "",
    "class LightEntity:",
    "    _attr_hs_color: tuple[float, float] | None",
    "    _attr_brightness: int | None",
]
for case in cases[:2]:
    blocks.extend("    " + line if line else "" for line in ast.unparse(case["base_method"]).splitlines())
blocks.extend(["", "class TikteckLight(LightEntity):"])
blocks.extend("    " + ast.unparse(case["declaration"]) for case in cases[:2])
blocks.extend([
    "",
    "reveal_type(TikteckLight().hs_color)",
    "reveal_type(TikteckLight().brightness)",
    "",
    "class MediaPlayerEntity:",
    "    _attr_volume_level: float | None",
])
blocks.extend("    " + line if line else "" for line in ast.unparse(cases[2]["base_method"]).splitlines())
blocks.extend([
    "",
    "class VlcDevice(MediaPlayerEntity):",
    "    " + ast.unparse(cases[2]["declaration"]),
    "",
    "reveal_type(VlcDevice().volume_level)",
    "",
])
(FILES / "homeassistant_cached_annotations_static.py").write_text("\n".join(blocks), encoding="utf-8")

values = [(list, [0, 0]), (int, 255), (float, 0.25)]
for case, (observed_type, observed_value) in zip(cases, values, strict=True):
    case["observed_type"] = observed_type.__name__
    case["observed_value"] = observed_value
    del case["base_method"]
    del case["declaration"]

output = {
    "python": platform.python_version(),
    "propcache": version("propcache"),
    "project_pin": "0.2.1",
    "results": cases,
    "limitation": (
        "Original property methods, annotation-only declarations, the Tikteck constructor, and "
        "the VLC async_update body were extracted into synthetic classes. Bulb and VLC I/O were "
        "stubbed and the VLC error wrapper was removed; these are not integration tests. "
        "No Home Assistant cache-invalidation metaclass was reconstructed, so values were read "
        "only after initialization/update before any prior property access. The benchmark uses "
        "propcache 0.5.4; the checkout pins 0.2.1. The observed list and float contradict "
        "their respective subclass annotations, but are not the descriptor-type mismatch "
        "reported by the unchanged underlying diagnostics."
    ),
}
(FILES / "homeassistant-cached-annotations-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Tikteck hs_color:", repr(light.hs_color), type(light.hs_color).__name__)
print("Tikteck brightness:", light.brightness, type(light.brightness).__name__)
print("VLC volume_level:", player.volume_level, type(player.volume_level).__name__)
