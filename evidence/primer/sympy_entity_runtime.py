import json
import os
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source = project / "sympy" / "geometry" / "tests" / "test_entity.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy import Circle, Line, Point
from sympy.core.cache import clear_cache
from sympy.geometry.tests.test_entity import test_reflect_entity_overrides


def describe(value):
    cls = type(value)
    return {
        "type": f"{cls.__module__}.{cls.__qualname__}",
        "repr": repr(value),
        "has_area": hasattr(value, "area"),
    }


events = []


def trace(frame, event, arg):
    if os.path.normcase(frame.f_code.co_filename) != os.path.normcase(str(source)):
        return None
    if (
        event == "line"
        and frame.f_lineno == 90
    ):
        local = frame.f_locals
        events.append(
            {
                "line": frame.f_lineno,
                "circle": describe(local["c"]),
                "reflected": describe(local["cr"]),
                "circle_area": repr(local["c"].area),
                "reflected_area": repr(local["cr"].area),
            }
        )
        sys.settrace(None)
        return None
    return trace


clear_cache()
print("Running the original test untraced", flush=True)
test_reflect_entity_overrides()
clear_cache()
print("Running the original test with a targeted trace", flush=True)
sys.settrace(trace)
try:
    test_reflect_entity_overrides()
finally:
    sys.settrace(None)
assert len(events) == 1
assert events[0]["circle"]["type"].endswith(".Circle")
assert events[0]["reflected"]["type"].endswith(".Circle")
assert events[0]["circle"]["has_area"] and events[0]["reflected"]["has_area"]

line = Line((0, 0), (1, 1))
degenerate = {
    "zero_radius": Circle((0, 0), 0),
    "collinear_points": Circle((0, 0), (1, 0), (2, 0)),
}
controls = {}
for name, original in degenerate.items():
    reflected = original.reflect(line)
    assert not hasattr(reflected, "area")
    controls[name] = {"original": describe(original), "reflected": describe(reflected)}
assert controls["zero_radius"]["reflected"]["type"].endswith(".Point2D")
assert controls["collinear_points"]["reflected"]["type"].endswith(".Segment2D")


class MarkedCircle(Circle):
    pass


marked = MarkedCircle(Point(1, 2), 3)
reflected = marked.reflect(line)
assert isinstance(reflected, MarkedCircle) and reflected.area == -marked.area
controls["subclass"] = {"original": describe(marked), "reflected": describe(reflected)}

output = {
    "fixture": str(project),
    "version_injected_in_memory": True,
    "tests": {"test_reflect_entity_overrides": {"untraced": "passed", "traced": "passed"}},
    "events": events,
    "controls": controls,
    "limitations": [
        "The original test uses a random pentagon-reflection slope; the circle assertion precedes that loop.",
        "The zero-radius and three-collinear-point controls use other Circle constructor arguments, not the fixed radius-three fixture.",
        "The test and these controls do not establish all possible custom subclasses or all geometry inputs.",
    ],
}
path = state / "sympy-entity-runtime.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("tests:", output["tests"])
print("circle event:", events)
print("controls:", controls)
print("saved:", path)
