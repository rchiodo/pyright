import ast
import copy
import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

from nexia.thermostat import NexiaThermostat


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = ROOT / r"homeassistant\components\nexia\number.py"
UTIL = ROOT / r"homeassistant\components\nexia\util.py"
FIXTURE = ROOT / r"tests\components\nexia\fixtures\mobile_houses_123456.json"
LEDGER = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record for record in LEDGER["projects"]["homeassistant"]["records"]
    if record["file"].endswith(r"\homeassistant\components\nexia\number.py")
    and record["start"]["line"] in {58, 59}
]
assert len(records) == 2 and all(record["verdict"] == "verified message refinement" for record in records)
assert all(not record["pairing_ambiguous"] for record in records)
assert version("nexia") == "2.0.8"

source_tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
owner = next(node for node in source_tree.body if isinstance(node, ast.ClassDef) and node.name == "NexiaFanSpeedEntity")
initializer = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
valid_range = next(arg for arg in initializer.args.args if arg.arg == "valid_range")
assert ast.unparse(valid_range.annotation) == "tuple[float, float]"
util_tree = ast.parse(UTIL.read_text(encoding="utf-8"), filename=str(UTIL))
percent_conv = next(node for node in util_tree.body if isinstance(node, ast.FunctionDef) and node.name == "percent_conv")


class StubEntity:
    def __init__(self, *args, **kwargs):
        pass


module = ast.Module(
    body=[
        ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
        copy.deepcopy(percent_conv),
        ast.ClassDef(
            name="NexiaFanSpeedEntity",
            bases=[ast.Name(id="StubEntity", ctx=ast.Load())],
            keywords=[],
            body=[copy.deepcopy(initializer)],
            decorator_list=[],
        ),
    ],
    type_ignores=[],
)
ast.fix_missing_locations(module)
namespace = {"StubEntity": StubEntity}
exec(compile(module, str(SOURCE), "exec"), namespace)
entity_type = namespace["NexiaFanSpeedEntity"]
init_code = entity_type.__init__.__code__


def run_case(thermostat_json):
    thermostat = NexiaThermostat(None, thermostat_json)
    assert thermostat.has_variable_fan_speed()
    bounds = thermostat.get_variable_fan_speed_limits()
    observed_lines = []

    def trace(frame, event, argument):
        if frame.f_code is init_code and event == "line" and frame.f_lineno in (58, 59):
            observed_lines.append(frame.f_lineno)
        return trace

    previous_trace = sys.gettrace()
    try:
        sys.settrace(trace)
        entity = entity_type(None, thermostat, bounds)
    finally:
        sys.settrace(previous_trace)
    assert observed_lines == [58, 59]
    return {
        "bounds": bounds,
        "result": [entity._attr_native_min_value, entity._attr_native_max_value],
        "result_types": [type(entity._attr_native_min_value).__name__, type(entity._attr_native_max_value).__name__],
        "observed_lines": observed_lines,
    }


payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
thermostats = payload["result"]["_links"]["child"][0]["data"]["items"]
assert len(thermostats) == 4
fixture_cases = [run_case(thermostat) for thermostat in thermostats]
for case in fixture_cases:
    assert case["bounds"] == (0.35, 1.0)
    assert case["result"] == [35.0, 100.0] and case["result_types"] == ["float", "float"]

altered_cases = []
for index in (0, -1):
    thermostat = copy.deepcopy(thermostats[0])
    fan_speed = next(setting for setting in thermostat["settings"] if setting["type"] == "fan_speed")
    fan_speed["values"][index] = None
    altered_cases.append(run_case(thermostat))
assert altered_cases[0]["bounds"] == (None, 1.0) and altered_cases[0]["result"] == [None, 100.0]
assert altered_cases[1]["bounds"] == (0.35, None) and altered_cases[1]["result"] == [35.0, None]

module_path = Path(sys.modules["nexia.thermostat"].__file__)
output = {
    "nexia_version": version("nexia"),
    "nexia_module": str(module_path),
    "nexia_module_sha256": hashlib.sha256(module_path.read_bytes()).hexdigest(),
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "utility": str(UTIL),
    "utility_sha256": hashlib.sha256(UTIL.read_bytes()).hexdigest(),
    "fixture": str(FIXTURE),
    "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
    "records": records,
    "fixture_cases": fixture_cases,
    "altered_cases": altered_cases,
    "limitation": (
        "The pinned nexia 2.0.8 package was installed only in this session's local directory. "
        "NexiaThermostat used the four original Home Assistant fixture records, while the "
        "Home Assistant initializer and percent_conv were extracted with a stubbed parent. "
        "This is not the original integration test or a live Nexia server. The two null "
        "cases deliberately alter the fixture and violate the initializer's tuple[float, float] "
        "annotation; they show no evidence that the actual service sends null."
    ),
}
(FILES / "homeassistant-nexia-fixture-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Original fixture:", len(fixture_cases), "thermostats -> [35.0, 100.0]")
print("Altered null bounds:", [case["result"] for case in altered_cases])
