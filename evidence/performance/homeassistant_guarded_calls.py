import __future__
import ast
import copy
import json
import subprocess
from enum import StrEnum
from pathlib import Path
from types import SimpleNamespace
from typing import cast


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SNAPSHOTS = Path(r"Q:\src\primer-cmp\bis\packages\snap")
NODE = Path(r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe")
PYTHON = Path(r"Q:\perfbench\venv\Scripts\python.exe")


def extract(relative, class_name, member, namespace):
    path = ROOT / relative
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    owner = copy.deepcopy(
        next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    )
    if member is not None:
        method = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == member)
        method.decorator_list = []
        owner.bases = []
        owner.keywords = []
        owner.decorator_list = []
        owner.body = [method]
    module = ast.fix_missing_locations(ast.Module(body=[owner], type_ignores=[]))
    exec(compile(module, str(path), "exec", flags=__future__.annotations.compiler_flag), namespace)
    return namespace[class_name]


unit = extract(r"homeassistant\const.py", "UnitOfTemperature", None, {"StrEnum": StrEnum})
media = extract(
    r"homeassistant\components\media_player\const.py", "MediaType", None, {"StrEnum": StrEnum}
)
calls = []


def temperature(value, from_unit):
    assert isinstance(from_unit, str)
    calls.append({"value": value, "unit": from_unit, "enum": isinstance(from_unit, unit)})
    return value


sensor = extract(
    r"homeassistant\components\isy994\sensor.py",
    "ISYSensorEntity",
    "native_value",
    {
        "UnitOfTemperature": unit,
        "ISY_VALUE_UNKNOWN": object(),
        "UOM_INDEX": "index",
        "UOM_ON_OFF": "on_off",
        "convert_isy_value_to_hass": lambda value, uom, precision: value,
        "cast": cast,
    },
)
isy = sensor()
isy.target = SimpleNamespace(prec=0)
isy.target_value = 10
isy.hass = SimpleNamespace(config=SimpleNamespace(units=SimpleNamespace(temperature=temperature)))
for value in (None, unit.CELSIUS, unit.FAHRENHEIT, "°C", "°F", "K"):
    isy.raw_unit_of_measurement = value
    assert isy.native_value() == 10
assert len(calls) == 4 and all(item["unit"] is not None for item in calls)
assert {item["enum"] for item in calls} == {True, False}

player_class = extract(
    r"homeassistant\components\philips_js\media_player.py",
    "PhilipsTVMediaPlayer",
    "media_image_url",
    {"MediaType": media},
)
player = player_class()
image_calls = []


def image_url(media_type, content_id, media_image_id=None):
    assert isinstance(media_type, str) and content_id
    image_calls.append({"media_type": media_type, "enum": isinstance(media_type, media)})
    return "url"


player.get_browse_image_url = image_url
player._attr_media_content_id = "id"
for value, expected in (
    (None, None),
    (media.APP, "url"),
    (media.CHANNEL, "url"),
    ("app", "url"),
    ("channel", "url"),
    ("other", None),
):
    player._attr_media_content_type = value
    assert player.media_image_url() == expected
player._attr_media_content_id = ""
player._attr_media_content_type = media.APP
assert player.media_image_url() is None
assert len(image_calls) == 4 and {item["enum"] for item in image_calls} == {True, False}

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["homeassistant"]["records"]
    if item["kind"] == "changed"
    and (
        (item["file"].endswith(r"\isy994\sensor.py") and item["start"]["line"] == 204)
        or (item["file"].endswith(r"\philips_js\media_player.py") and item["start"]["line"] == 203)
    )
]
assert len(records) == 2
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
        *sorted({record["file"] for record in records}),
    ]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{sha}: {run.stderr}")
    diagnostics = json.loads(run.stdout)["generalDiagnostics"]
    matched = []
    for record in records:
        found = [
            item
            for item in diagnostics
            if item["file"].casefold() == record["file"]
            and item["range"]["start"]["line"] + 1 == record["start"]["line"]
            and item["range"]["start"]["character"] + 1 == record["start"]["character"]
            and item.get("rule") == record[f"{version}_rule"]
            and item["message"] == record[f"{version}_message"]
        ]
        assert len(found) == 1, (sha, record["file"], record["start"])
        matched.append(found[0])
    results.append({"snapshot": sha, "matched": matched})
    print(sha, "matched:", len(matched), flush=True)

output = FILES / "homeassistant-guarded-calls.json"
output.write_text(
    json.dumps(
        {
            "benchmark_records": records,
            "results": results,
            "isy_temperature_calls": calls,
            "philips_image_calls": image_calls,
            "limitation": (
                "The original methods and enums ran with stubbed dependencies and ordinary "
                "stored attributes; this is not a full integration or concurrency test."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print("Both guards exclude None and allow matching strings as well as StrEnum members.")
print("saved:", output)
