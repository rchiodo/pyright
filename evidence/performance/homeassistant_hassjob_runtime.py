import __future__
import ast
import asyncio
import copy
import enum
import json
from functools import partial
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
core_path = ROOT / r"homeassistant\core.py"
service_path = ROOT / r"homeassistant\helpers\service.py"
core = ast.parse(core_path.read_text(encoding="utf-8"), filename=str(core_path))
service = ast.parse(service_path.read_text(encoding="utf-8"), filename=str(service_path))


def original_class(tree, name):
    return copy.deepcopy(next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == name))


def original_method(owner, name):
    matches = [
        node for node in owner.body
        if isinstance(node, ast.FunctionDef)
        and node.name == name
        and not (len(node.body) == 1 and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant))
    ]
    assert len(matches) == 1, name
    result = copy.deepcopy(matches[0])
    result.decorator_list = []
    return result


def execute(tree, filename, namespace):
    module = ast.fix_missing_locations(ast.Module(body=tree, type_ignores=[]))
    exec(compile(module, str(filename), "exec", flags=__future__.annotations.compiler_flag), namespace)


def cached_job_type(method):
    return property(lambda self: self._cache["job_type"])


namespace = {
    "enum": enum,
    "under_cached_property": cached_job_type,
    "asyncio": asyncio,
    "TYPE_CHECKING": False,
    "partial": partial,
    "create_eager_task": lambda coro, name, loop: loop.create_task(coro, name=name),
}
hass_type = original_class(core, "HassJobType")
job = original_class(core, "HassJob")
owner = original_class(core, "HomeAssistant")
fake_hass = ast.ClassDef(
    name="HomeAssistant",
    bases=[],
    keywords=[],
    body=[original_method(owner, "_async_add_hass_job"), original_method(owner, "async_run_hass_job")],
    decorator_list=[],
)
execute([hass_type, job, fake_hass], core_path, namespace)
handler = copy.deepcopy(
    next(
        node for node in service.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_handle_entity_call"
    )
)
handler.decorator_list = []
execute([handler], service_path, namespace)
JobType = namespace["HassJobType"]
HomeAssistant = namespace["HomeAssistant"]
handle = namespace["_handle_entity_call"]


class Entity:
    entity_id = "demo.entity"

    def __init__(self):
        self.calls = []
        self.context = None

    def async_set_context(self, context):
        self.context = context

    def get_hassjob_type(self, name):
        return {
            "callback": JobType.Callback,
            "async_action": JobType.Coroutinefunction,
            "sync_action": JobType.Executor,
        }[name]

    def callback(self, *, number):
        self.calls.append(("callback", number))

    async def async_action(self, *, number):
        self.calls.append(("async", number))
        return {"result": number}

    def sync_action(self, *, number):
        self.calls.append(("sync", number))
        return {"result": number}


async def run():
    hass = HomeAssistant()
    hass.loop = asyncio.get_running_loop()
    hass._tasks = set()
    hass._background_tasks = set()
    entity = Entity()
    results = {}
    for name in ("callback", "async_action", "sync_action"):
        result = await handle(hass, entity, name, {"number": 7}, "context")
        results[name] = result
        assert entity.context == "context"
    assert results == {
        "callback": None,
        "async_action": {"result": 7},
        "sync_action": {"result": 7},
    }
    assert entity.calls == [("callback", 7), ("async", 7), ("sync", 7)]
    return results


results = asyncio.run(run())
output = FILES / "homeassistant-hassjob-runtime.json"
output.write_text(
    json.dumps(
        {
            "results": results,
            "source": [str(core_path), str(service_path)],
            "limitation": (
                "The original HassJob, scheduling methods, and entity handler were extracted. "
                "The cached-property adapter, eager task creation, entity, and HomeAssistant "
                "initialization were stubbed; this is not a full Home Assistant integration."
            ),
        },
        indent=2,
    ),
    encoding="utf-8",
)
print("Original service handler exercised callback, coroutine, and executor paths:", results)
print("saved:", output)
