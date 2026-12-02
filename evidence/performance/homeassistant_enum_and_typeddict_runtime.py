import ast
import copy
import json
from enum import IntFlag
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(r"Q:\perfbench\projects\homeassistant")


def class_node(relative, name):
    source = (ROOT / relative).read_text(encoding="utf-8")
    return next(
        node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == name
    )


def extracted_class(relative, name, methods, namespace):
    owner = class_node(relative, name)
    body = []
    for method_name in methods:
        method = copy.deepcopy(
            next(
                node
                for node in owner.body
                if isinstance(node, ast.FunctionDef) and node.name == method_name
            )
        )
        method.decorator_list = []
        body.append(method)
    module = ast.Module(
        body=[ast.ClassDef(name=name, bases=[], keywords=[], body=body, decorator_list=[])],
        type_ignores=[],
    )
    ast.fix_missing_locations(module)
    exec(compile(module, str(ROOT / relative), "exec"), namespace)
    return namespace[name]


def extracted_flag(relative, name):
    node = copy.deepcopy(class_node(relative, name))
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"IntFlag": IntFlag}
    exec(compile(module, str(ROOT / relative), "exec"), namespace)
    return namespace[name]


climate_flag = extracted_flag(r"homeassistant\components\climate\const.py", "ClimateEntityFeature")
cover_flag = extracted_flag(r"homeassistant\components\cover\__init__.py", "CoverEntityFeature")
attribute = SimpleNamespace(MODE="mode", HUMIDIFICATION_AVAILABLE="humidification")
climate = extracted_class(
    r"homeassistant\components\aprilaire\climate.py",
    "AprilaireClimate",
    ["supported_features"],
    {"Attribute": attribute, "ClimateEntityFeature": climate_flag},
)
climate_results = []
for mode in (5, 3):
    for humidity in (2, 0):
        instance = climate()
        instance.coordinator = SimpleNamespace(
            data={attribute.MODE: mode, attribute.HUMIDIFICATION_AVAILABLE: humidity}
        )
        features = instance.supported_features()
        assert isinstance(features, climate_flag)
        assert bool(features & climate_flag.TARGET_TEMPERATURE_RANGE) == (mode == 5)
        assert bool(features & climate_flag.TARGET_HUMIDITY) == (humidity == 2)
        climate_results.append({"mode": mode, "humidity": humidity, "value": int(features)})

cover_results = []
for class_name, method_name, required in (
    (
        "CoverPositionMixin",
        "_set_position_values",
        cover_flag.OPEN | cover_flag.CLOSE | cover_flag.SET_POSITION | cover_flag.STOP,
    ),
    (
        "CoverTiltMixin",
        "_set_tilt_values",
        cover_flag.OPEN_TILT | cover_flag.CLOSE_TILT | cover_flag.SET_TILT_POSITION | cover_flag.STOP_TILT,
    ),
):
    cls = extracted_class(
        r"homeassistant\components\zwave_js\cover.py",
        class_name,
        [method_name],
        {
            "CoverEntityFeature": cover_flag,
            "ZwaveValue": object,
            "TARGET_VALUE_PROPERTY": "target",
        },
    )
    for initial in (None, cover_flag.OPEN_TILT):
        instance = cls()
        instance._attr_supported_features = initial
        current = SimpleNamespace(property_key="position")
        target = SimpleNamespace(property_key="position")
        stop = SimpleNamespace(property_key="position")
        getattr(instance, method_name)(current, target, stop)
        assert isinstance(instance._attr_supported_features, cover_flag)
        assert instance._attr_supported_features & required == required
        cover_results.append(
            {
                "class": class_name,
                "initial": None if initial is None else int(initial),
                "value": int(instance._attr_supported_features),
            }
        )

face_cls = extracted_class(
    r"homeassistant\components\image_processing\__init__.py",
    "ImageProcessingFaceEntity",
    ["state"],
    {"ATTR_CONFIDENCE": "confidence", "ATTR_NAME": "name", "ATTR_MOTION": "motion"},
)
face_results = []
for faces, expected in (
    ([{"confidence": 95.0, "name": "Ada"}], "Ada"),
    ([{"confidence": 95.0, "motion": "smile"}], "smile"),
    ([{"confidence": 95.0, "name": "Ada", "motion": "smile"}], "Ada"),
    ([{"confidence": 95.0}], None),
    ([{"name": "Ada"}], None),
):
    instance = face_cls()
    instance.confidence = 80.0
    instance.total_faces = len(faces)
    instance.faces = faces
    observed = instance.state()
    assert observed == expected
    face_results.append({"faces": faces, "result": observed})

result = {
    "climate_results": climate_results,
    "cover_results": cover_results,
    "face_results": face_results,
    "limitation": (
        "The original flag definitions and method bodies were extracted; decorators and "
        "inheritance were removed and external objects were represented by simple stubs. "
        "This is not a full Home Assistant integration run."
    ),
}
output = Path(__file__).with_name("homeassistant-enum-and-typeddict-runtime.json")
output.write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Climate flag cases:", len(climate_results))
print("Cover flag cases:", len(cover_results))
print("TypedDict guarded access cases:", len(face_results))
print("saved:", output)
