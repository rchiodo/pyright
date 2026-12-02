import __future__
import ast
import asyncio
import copy
import enum
import functools
import hashlib
import json
import sys
from importlib.metadata import version
from pathlib import Path

from propcache import under_cached_property


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = ROOT / r"homeassistant\core.py"
UTILITY = ROOT / r"homeassistant\util\async_.py"
PROBE = FILES / "homeassistant_hassjob_type_probe.py"
ledger = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record for record in ledger["projects"]["homeassistant"]["records"]
    if record["file"].endswith(r"\homeassistant\core.py") and record["start"]["line"] == 759
]
assert len(records) == 1
assert records[0]["verdict"] == "verified message refinement" and not records[0]["pairing_ambiguous"]
assert version("propcache") == "0.5.4"

core = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
utility = ast.parse(UTILITY.read_text(encoding="utf-8"), filename=str(UTILITY))
probe = ast.parse(PROBE.read_text(encoding="utf-8"), filename=str(PROBE))


def original(tree, name, kind):
    return copy.deepcopy(next(node for node in tree.body if isinstance(node, kind) and node.name == name))


def execute(nodes, filename, namespace):
    module = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    exec(compile(module, str(filename), "exec", flags=__future__.annotations.compiler_flag), namespace)


job_owner = original(core, "HomeAssistant", ast.ClassDef)
job_method = next(
    copy.deepcopy(node) for node in job_owner.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "_async_add_hass_job"
    and len(node.body) > 1
)
job_method.decorator_list = []
fake_homeassistant = ast.ClassDef(
    name="HomeAssistant",
    bases=[],
    keywords=[],
    body=[job_method],
    decorator_list=[],
)
namespace = {
    "enum": enum,
    "asyncio": asyncio,
    "functools": functools,
    "under_cached_property": under_cached_property,
    "TYPE_CHECKING": False,
    "Task": asyncio.Task,
    "get_running_loop": asyncio.get_running_loop,
}
execute([original(utility, "create_eager_task", ast.FunctionDef)], UTILITY, namespace)
execute(
    [
        original(core, "callback", ast.FunctionDef),
        original(core, "is_callback", ast.FunctionDef),
        original(core, "HassJobType", ast.ClassDef),
        original(core, "HassJob", ast.ClassDef),
        original(core, "get_hassjob_callable_job_type", ast.FunctionDef),
        fake_homeassistant,
    ],
    SOURCE,
    namespace,
)
execute([original(probe, "maybe_coroutine", ast.FunctionDef)], PROBE, namespace)
HassJob = namespace["HassJob"]
JobType = namespace["HassJobType"]
HomeAssistant = namespace["HomeAssistant"]
maybe_coroutine = namespace["maybe_coroutine"]
callback = namespace["callback"]
observed_code = HomeAssistant._async_add_hass_job.__code__


async def immediate():
    return 7


async def pending():
    await asyncio.sleep(0)
    return 42


async def run():
    hass = HomeAssistant()
    hass.loop = asyncio.get_running_loop()
    hass._tasks = set()
    hass._background_tasks = set()
    results = []

    def invoke(job):
        lines = []

        def trace(frame, event, argument):
            if frame.f_code is observed_code and event == "line" and frame.f_lineno == 759:
                lines.append(frame.f_lineno)
            return trace

        old_trace = sys.gettrace()
        try:
            sys.settrace(trace)
            try:
                return hass._async_add_hass_job(job), lines, None
            except TypeError as error:
                return None, lines, f"{type(error).__name__}: {error}"
        finally:
            sys.settrace(old_trace)

    for name, function, expected, is_pending in (
        ("immediate-coroutine", immediate, 7, False),
        ("pending-coroutine", pending, 42, True),
    ):
        job = HassJob(function)
        assert job.job_type is JobType.Coroutinefunction
        task, lines, error = invoke(job)
        assert lines == [759] and error is None and task is not None
        assert task.done() is not is_pending
        result = await task
        assert result == expected
        await asyncio.sleep(0)
        assert not hass._tasks
        results.append({"case": name, "job_type": job.job_type.name, "lines": lines, "result": result})

    callback_results = []

    @callback
    def call():
        callback_results.append(9)

    job = HassJob(call)
    assert job.job_type is JobType.Callback
    task, lines, error = invoke(job)
    assert task is None and lines == [] and error is None
    await asyncio.sleep(0)
    assert callback_results == [9]
    results.append({"case": "inferred-callback", "job_type": job.job_type.name, "lines": lines, "result": 9})

    job = HassJob(maybe_coroutine)
    assert job.job_type is JobType.Executor
    task, lines, error = invoke(job)
    assert lines == [] and error is None and task is not None
    assert await task == 7
    await asyncio.sleep(0)
    assert not hass._tasks
    results.append({"case": "inferred-executor", "job_type": job.job_type.name, "lines": lines, "result": 7})

    job = HassJob(maybe_coroutine, job_type=JobType.Coroutinefunction)
    assert job.job_type is JobType.Coroutinefunction
    task, lines, error = invoke(job)
    assert task is None and lines == [759] and error == "TypeError: a coroutine was expected, got 7"
    results.append({"case": "explicit-mismatched-type", "job_type": job.job_type.name, "lines": lines, "error": error})
    return results


results = asyncio.run(run())
output = {
    "python_version": sys.version,
    "propcache_version": version("propcache"),
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "utility": str(UTILITY),
    "utility_sha256": hashlib.sha256(UTILITY.read_bytes()).hexdigest(),
    "probe": str(PROBE),
    "probe_sha256": hashlib.sha256(PROBE.read_bytes()).hexdigest(),
    "records": records,
    "cases": results,
    "limitation": (
        "The original HassJob, job-type classifier, scheduling method and create_eager_task "
        "were extracted, with a synthetic HomeAssistant and targets. The runtime used the "
        "benchmark's propcache 0.5.4 rather than the checkout's 0.2.1 requirement. The "
        "mismatched explicit job_type case is deliberately inconsistent; this does not show "
        "that a real integration supplies such a pair or that all real callers are safe."
    ),
}
(FILES / "homeassistant-hassjob-contract-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Inferred coroutine, callback and executor jobs succeeded; a deliberately mismatched explicit type raised TypeError.")
