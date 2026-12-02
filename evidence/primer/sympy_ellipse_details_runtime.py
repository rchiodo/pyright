import ast
import collections
import json
from pathlib import Path
import sys
import time
import types


here = Path(__file__).resolve().parent
root = Path(r"Q:\src\primer-cmp\base\projects\sympy")
source_path = root / r"sympy\geometry\tests\test_ellipse.py"
source = source_path.read_text(encoding="utf-8")
tree = ast.parse(source, filename=str(source_path))
records = {
    entry["id"]: entry
    for entry in json.loads((here / "verification.json").read_text(encoding="utf-8"))
    if entry["id"] in {1676, 1677, 1678, 1679, 1680}
}
assert set(records) == {1676, 1677, 1678, 1679, 1680}
targets = collections.defaultdict(list)
intersection = [
    node for node in ast.walk(tree)
    if isinstance(node, ast.Call) and node.lineno == 303
    and ast.unparse(node) == "e1.intersection(e2)"
]
assert len(intersection) == 1
targets[id(intersection[0])].extend((1676, 1677))
for identifier in (1678, 1679, 1680):
    record = records[identifier]
    position = (record["line"], record["col"] - 1)
    attributes = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and node.attr == "area"
        and (node.lineno, node.col_offset) <= position < (node.end_lineno, node.end_col_offset)
    ]
    assert len(attributes) == 1, (identifier, len(attributes))
    targets[id(attributes[0].value)].append(identifier)


class Instrument(ast.NodeTransformer):
    def visit(self, node):
        node_id = id(node)
        node = super().visit(node)
        if node_id in targets:
            return ast.copy_location(
                ast.Call(func=ast.Name(id="_witness", ctx=ast.Load()),
                         args=[node, ast.Constant(value=tuple(targets[node_id]))], keywords=[]),
                node,
            )
        return node


tree = ast.fix_missing_locations(Instrument().visit(tree))
sys.path.insert(0, str(root))
sys.dont_write_bytecode = True
version = types.ModuleType("sympy._version")
version.__version__ = "0+local"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
import sympy


observed = collections.defaultdict(list)


def witness(value, ids):
    for identifier in ids:
        item = {"type": type(value).__name__}
        if identifier in (1676, 1677):
            item["is_list"] = isinstance(value, list)
            item["element_types"] = sorted({type(element).__name__ for element in value}) if isinstance(value, list) else []
        else:
            item["has_area"] = hasattr(value, "area")
        observed[identifier].append(item)
    return value


module = types.ModuleType("_ellipse_details_probe")
module.__file__ = str(source_path)
module.__dict__["_witness"] = witness
exec(compile(tree, str(source_path), "exec"), module.__dict__)
durations = {}
for name in ("test_ellipse_geom", "test_reflect"):
    started = time.monotonic()
    getattr(module, name)()
    durations[name] = time.monotonic() - started
    print(name, "passed", round(durations[name], 3), "seconds", flush=True)
assert set(observed) == set(records)
assert all(observed[identifier] and all(item["is_list"] for item in observed[identifier])
           for identifier in (1676, 1677))
assert all(observed[identifier] and all(item["has_area"] for item in observed[identifier])
           for identifier in (1678, 1679, 1680))

from sympy import Circle, Ellipse, Line, Point, Triangle, oo


def iteration_failure(value):
    try:
        iter(value)
    except TypeError as exc:
        return f"{type(exc).__name__}: {exc}"
    raise AssertionError(f"unexpectedly iterable: {type(value).__name__}")


ellipse = Ellipse((0, 0), 5, 10)
circle = Circle((0, 0), 3)
coincident_ellipse = ellipse.intersection(ellipse)
coincident_circle = circle.intersection(circle)
ordinary_line = ellipse.intersection(Line((0, 0), (0, 1)))
assert coincident_ellipse is ellipse and coincident_circle is circle
assert isinstance(ordinary_line, list)
try:
    Point(0, 0).reflect(Line((0, 0), slope=0)).area
except AttributeError as exc:
    point_failure = f"{type(exc).__name__}: {exc}"
else:
    raise AssertionError("a point unexpectedly has an area")


def area_failure(value):
    try:
        value.area
    except AttributeError as exc:
        return f"{type(exc).__name__}: {exc}"
    raise AssertionError(f"unexpected area: {type(value).__name__}")


zero_ellipse = Ellipse((1, 0), 0, 0)
zero_triangle = Triangle((0, 0), (0, 0), (0, 0))
degenerate_reflections = {
    "ellipse_horizontal": zero_ellipse.reflect(Line((1, 0), slope=0)),
    "ellipse_vertical": zero_ellipse.reflect(Line((1, 0), slope=oo)),
    "triangle_horizontal": zero_triangle.reflect(Line((0, 0), slope=0)),
}
assert all(isinstance(value, Point) for value in degenerate_reflections.values())
segment_reflection = Ellipse((1, 0), 0, 2).reflect(Line((1, 0), slope=0))
assert type(segment_reflection).__name__ == "Segment2D"
controls = {
    "same_ellipse": {"type": type(coincident_ellipse).__name__, "iteration": iteration_failure(coincident_ellipse)},
    "same_circle": {"type": type(coincident_circle).__name__, "iteration": iteration_failure(coincident_circle)},
    "ellipse_line_intersection": {"type": type(ordinary_line).__name__, "elements": len(ordinary_line)},
    "degenerate_zero_radius_ellipse": type(Ellipse((0, 0), 0, 0)).__name__,
    "degenerate_one_radius_ellipse": type(Ellipse((0, 0), 0, 2)).__name__,
    "point_reflection_area": point_failure,
    "degenerate_reflections": {
        key: {"type": type(value).__name__, "area": area_failure(value)}
        for key, value in degenerate_reflections.items()
    },
    "segment_reflection": {"type": type(segment_reflection).__name__, "area": area_failure(segment_reflection)},
}
output = {
    "python": sys.version,
    "sympy_version": sympy.__version__,
    "original_test_outcomes": {name: "passed" for name in durations},
    "test_durations_seconds": durations,
    "observations": {str(identifier): observed[identifier] for identifier in sorted(observed)},
    "controls": controls,
}
(here / "sympy-ellipse-details-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(json.dumps(output, indent=2, ensure_ascii=False), flush=True)
