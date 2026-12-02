"""Run Trio's original coroutine-error handler with native and custom coroutines."""
import __future__
import ast
import collections.abc
import pathlib
import types
from collections.abc import Coroutine, Generator

path = pathlib.Path(r"Q:\src\primer-cmp\base\projects\trio\src\trio\_util.py")
tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
handler = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
               and node.name == "coroutine_or_error")
env = {"collections": collections, "sniffio_loop": types.SimpleNamespace(name=None)}
exec(compile(ast.Module(body=[handler], type_ignores=[]), str(path), "exec",
             flags=__future__.annotations.compiler_flag), env)


class Nameless(Coroutine[object, object, None]):
    def __await__(self) -> Generator[object, object, None]:
        if False:
            yield None
        return None

    def send(self, value: object) -> object:
        raise StopIteration

    def throw(self, typ, val=None, tb=None):
        raise typ if val is None else val

    def close(self) -> None:
        pass


async def native() -> None:
    pass


try:
    env["coroutine_or_error"](native())
except TypeError as exc:
    assert "Trio was expecting an async function" in str(exc)
    print("native: intended TypeError with guidance")
else:
    raise AssertionError("native coroutine unexpectedly accepted")

try:
    env["coroutine_or_error"](Nameless())
except AttributeError as exc:
    assert "__name__" in str(exc)
    print("nameless Coroutine: AttributeError while building guidance:", exc)
else:
    raise AssertionError("expected missing-name failure")
