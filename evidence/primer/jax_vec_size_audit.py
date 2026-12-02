"""Execute the original vector-size control-flow slices with simulated dtypes."""
import ast
import json
import math
import pathlib
import sys
import types

root = pathlib.Path(r"Q:\src\primer-cmp\base\projects\jax")
here = pathlib.Path(__file__).parent
records = json.loads((here / "attributed.json").read_text(encoding="utf-8"))
ids = set(range(346, 354))
selected = [row for row in records if row["id"] in ids]
assert {row["id"] for row in selected} == ids


class FakeJnp:
    integer = "integer"

    @staticmethod
    def issubdtype(dtype, kind):
        return dtype == kind

    @staticmethod
    def finfo(dtype):
        assert dtype == "float"
        return types.SimpleNamespace(bits=16)


events = []
for relative in sorted({row["file"] for row in selected}):
    source = root / relative
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    func = next(node for node in tree.body if isinstance(node, ast.FunctionDef))
    start = next(
        index for index, node in enumerate(func.body)
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Call)
        and ast.unparse(node.test.func) == "jnp.issubdtype"
    )
    end = next(
        index for index, node in enumerate(func.body[start:], start)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "min_transfer_elems"
                for target in node.targets)
    )
    args = ast.arguments(
        posonlyargs=[], args=[ast.arg(arg=name) for name in
                              ("vec_size", "dtype", "tile_size", "output_size", "output_shape")],
        kwonlyargs=[], kw_defaults=[], defaults=[],
    )
    sliced = ast.FunctionDef(
        name="run_slice", args=args,
        body=func.body[start:end + 1] + [ast.Return(value=ast.Name(id="vec_size", ctx=ast.Load()))],
        decorator_list=[],
    )
    module = ast.fix_missing_locations(ast.Module(body=[sliced], type_ignores=[]))
    env = {"jnp": FakeJnp(), "math": math}
    exec(compile(module, str(source), "exec"), env)
    location_ids = {row["line"]: row["id"] for row in selected if row["file"] == relative}

    def trace(frame, event, arg):
        if event == "line" and frame.f_code.co_filename == str(source) and frame.f_lineno in location_ids:
            value = frame.f_locals["vec_size"]
            assert value is not None
            events.append({"id": location_ids[frame.f_lineno], "vec_size": value,
                           "dtype": frame.f_locals["dtype"]})
        return trace

    cases = [(None, "integer", None), (1, "integer", None), (None, "float", None),
             (4, "float", None), (None, "float", 512)]
    sys.settrace(trace)
    try:
        for vec_size, dtype, tile_size in cases:
            result = env["run_slice"](vec_size, dtype, tile_size, 1024, (1024,))
            assert isinstance(result, int) and result > 0
        try:
            env["run_slice"](2, "integer", None, 1024, (1024,))
        except ValueError:
            pass
        else:
            raise AssertionError("invalid integer vector size was accepted")
    finally:
        sys.settrace(None)

assert {event["id"] for event in events} == ids
(here / "jax_vec_size_audit.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
print("Executed both original control-flow slices; all eight diagnostic lines reached with non-None vec_size.")
print("Validated inferred integer/float, explicit sizes, tile-limited sizing, and invalid integer size.")
