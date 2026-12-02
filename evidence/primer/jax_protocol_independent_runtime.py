import sys

sys.path.pop(0)

import ast
import json
from pathlib import Path

import jax
import jax.numpy as jnp
import jaxlib
from jax._src import core as jax_core
from jax._src import lax_reference
from jax._src.pallas import mpmd
from jax._src.state.discharge import discharge_state
from jax._src.state.primitives import with_memory_space_constraint_p
from jax.experimental import pallas as pl
from jax.experimental.pallas import tpu as pltpu
import numpy as np


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\jax")
lax_path = project / r"jax\_src\lax_reference.py"
mpmd_path = project / r"jax\_src\pallas\mpmd.py"
test_path = project / r"tests\pallas\tpu_pallas_state_test.py"
assert Path(lax_reference.__file__).resolve() == lax_path.resolve()
assert Path(mpmd.__file__).resolve() == mpmd_path.resolve()
assert jax.default_backend() == "cpu"

current = ""
events = []


def trace(frame, event, arg):
    source = Path(frame.f_code.co_filename)
    if source == lax_path and event == "line" and frame.f_lineno == 517:
        lhs, rhs = frame.f_locals["lhs_axis_ids"], frame.f_locals["rhs_axis_ids"]
        assert all(type(value) is int for value in (*lhs, *rhs))
        events.append({"case": current, "line": 517, "lhs": list(lhs), "rhs": list(rhs)})
    elif source == mpmd_path and frame.f_code.co_name == "_mpmd_map_discharge_rule":
        if event == "line" and frame.f_lineno == 342:
            local = frame.f_locals
            updated = local["updated_refs"][local["out_idx"]]
            events.append({"case": current, "line": 342, "updated": type(updated).__name__})
        elif event == "return" and arg is not None:
            events.append({"case": current, "returned": [type(value).__name__ for value in arg[0]]})
    return trace


cases = [
    ((3, 3, 2), (3, 2, 4), (([2], [1]), ([0], [0]))),
    ((3, 3, 2), (2, 3, 4), (([2], [0]), ([0], [1]))),
    ((3, 4, 2, 4), (3, 4, 3, 2), (([2], [3]), ([0, 1], [0, 1]))),
]
results = []
sys.settrace(trace)
try:
    for index, (lhs_shape, rhs_shape, dimensions) in enumerate(cases):
        for dtype in (np.int32, np.float32):
            current = f"dot-{index}-{dtype.__name__}"
            lhs = np.arange(np.prod(lhs_shape), dtype=dtype).reshape(lhs_shape)
            rhs = np.arange(np.prod(rhs_shape), dtype=dtype).reshape(rhs_shape)
            result = lax_reference.dot_general(lhs, rhs, dimensions)
            expected = np.asarray(jax.lax.dot_general(lhs, rhs, dimensions))
            np.testing.assert_array_equal(result, expected)
            results.append(current)

    names = {
        "test_mpmd_map_with_memory_space_and_input_output_aliases",
        "test_mpmd_map_with_memory_space_and_captured_ref",
    }
    tree = ast.parse(test_path.read_text(encoding="utf-8"), filename=str(test_path))
    methods = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in methods} == names and all(not node.decorator_list for node in methods)
    namespace = {
        "jax": jax, "jnp": jnp, "jax_core": jax_core, "mpmd": mpmd, "discharge_state": discharge_state,
        "with_memory_space_constraint_p": with_memory_space_constraint_p, "pl": pl, "pltpu": pltpu,
    }
    exec(compile(ast.fix_missing_locations(ast.Module(methods, [])), str(test_path), "exec"), namespace)

    class Assertions:
        def assertLen(self, actual, expected):
            assert len(actual) == expected

        def assertEqual(self, actual, expected):
            assert actual == expected

        def assertIsInstance(self, actual, expected):
            assert isinstance(actual, expected)

    for name in sorted(names):
        current = name
        namespace[name](Assertions())
        results.append(name)
finally:
    sys.settrace(None)

assert sum(event.get("line") == 517 for event in events) == 6
assert any(event.get("line") == 342 and event["updated"] == "DynamicJaxprTracer" for event in events)
assert any("DynamicJaxprTracer" in event.get("returned", []) for event in events)
try:
    np.einsum(np.array([1]), [None], np.array([1]), [0], [0])
except TypeError as error:
    none_axis_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("An actual None axis should not be accepted by einsum")
output = {
    "python": sys.version, "jax": jax.__version__, "jaxlib": jaxlib.__version__, "numpy": np.__version__,
    "backend": jax.default_backend(), "results": results, "events": events, "none_axis_error": none_axis_error,
    "limitations": [
        "The original MPMD method bodies ran with assertion shims and without TPU-only class setup.",
        "MPMD trace/discharge ran on CPU; no TPU kernel was executed.",
        "Runtime is Python 3.12; primer analysis targeted Python 3.11.",
    ],
}
(here / "jax-protocol-independent-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Six original-shape JAX dot cases and two MPMD test bodies passed on CPU.")
