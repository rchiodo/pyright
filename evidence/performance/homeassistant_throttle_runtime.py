import __future__
import ast
import asyncio
import copy
import json
import sys
import threading
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path


SOURCE = Path(r"Q:\perfbench\projects\homeassistant\homeassistant\util\__init__.py")
tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
owner = copy.deepcopy(next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Throttle"))
module = ast.fix_missing_locations(ast.Module(body=[owner], type_ignores=[]))
namespace = {
    "asyncio": asyncio,
    "threading": threading,
    "wraps": wraps,
    "utcnow": lambda: datetime.now(timezone.utc),
}
exec(compile(module, str(SOURCE), "exec", flags=__future__.annotations.compiler_flag), namespace)
throttle = namespace["Throttle"](timedelta(hours=1))


@throttle
def operation():
    return lambda: "ran"


seen = set()


def trace(frame, event, arg):
    if event == "line" and frame.f_code.co_filename == str(SOURCE):
        seen.add(frame.f_lineno)
    return trace


sys.settrace(trace)
try:
    first = operation()
    assert callable(first) and first() == "ran"
    assert operation() is None
    lock = operation._throttle[id(throttle)][0]
    with lock:
        assert operation() is None
finally:
    sys.settrace(None)
assert {177, 188} <= seen

output = Path(__file__).with_name("homeassistant-throttle-runtime.json")
output.write_text(
    json.dumps(
        {
            "source": str(SOURCE),
            "function": "Throttle.__call__.wrapper",
            "declared_return": "Callable | Coroutine",
            "normal_call": "callable",
            "within_interval": None,
            "lock_already_held": None,
            "observed_lines": sorted(seen & {177, 188}),
            "limitation": (
                "The original Throttle class was extracted and given a standard datetime "
                "clock; this is not a full Home Assistant integration run."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("Both original throttled return paths yield None; lines 177 and 188 executed.")
print("saved:", output)
