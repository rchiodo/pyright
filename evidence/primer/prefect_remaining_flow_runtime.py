from __future__ import annotations

import ast
import asyncio
import copy
import hashlib
import json
import sys
import types
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import dask
import dask.dataframe as dd
import numpy as np
import pandas as pd
from azure.storage.blob.aio import BlobClient, ContainerClient
from importlib.metadata import version


ROOT = Path(r"Q:\src\primer-cmp\base\projects\prefect")
HERE = Path(__file__).resolve().parent
PATHS = {
    "flows": ROOT / r"src\prefect\flows.py",
    "credentials": ROOT / r"src\integrations\prefect-azure\prefect_azure\credentials.py",
    "azure_tests": ROOT / r"src\integrations\prefect-azure\tests\test_credentials.py",
    "azure_fixtures": ROOT / r"src\integrations\prefect-azure\tests\conftest.py",
    "dask_tests": ROOT / r"src\integrations\prefect-dask\tests\test_task_runners.py",
    "dbt_runner": ROOT / r"src\integrations\prefect-dbt\prefect_dbt\core\runner.py",
    "dbt_tests": ROOT / r"src\integrations\prefect-dbt\tests\core\test_runner.py",
}


def extract(path: Path, names: list[str], namespace: dict, class_name: str | None = None) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    body = tree.body
    if class_name:
        body = next(node.body for node in body if isinstance(node, ast.ClassDef) and node.name == class_name)
    chosen = []
    for name in names:
        matches = [
            node for node in body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == name
            and not any(isinstance(dec, ast.Name) and dec.id == "overload" for dec in node.decorator_list)
        ]
        assert len(matches) == 1, (path, name, len(matches))
        node = copy.deepcopy(matches[0])
        node.decorator_list = []
        chosen.append(node)
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    module = ast.fix_missing_locations(ast.Module(body=[future, *chosen], type_ignores=[]))
    exec(compile(module, str(path), "exec"), namespace)


def package(name: str) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__path__ = []
    sys.modules[name] = module
    if "." in name:
        parent, child = name.rsplit(".", 1)
        setattr(sys.modules[parent], child, module)
    return module


package("prefect")
package("prefect.utilities")
visualization = package("prefect.utilities.visualization")
visualization.get_task_viz_tracker = lambda: None
visualization.track_viz_task = lambda *args: None
engine = package("prefect.flow_engine")
flow_returns = []


def run_flow(*, flow, parameters, wait_for, return_type):
    assert wait_for is None and return_type == "result"
    result = flow.fn(**parameters)
    flow_returns.append(type(result).__name__)
    return result


engine.run_flow = run_flow
flow_namespace = {"get_call_parameters": lambda fn, args, kwargs: dict(kwargs)}
extract(PATHS["flows"], ["__call__"], flow_namespace, "Flow")


class SourceFlow:
    __call__ = flow_namespace["__call__"]

    def __init__(self, fn):
        self.fn = fn
        self.name = fn.__name__
        self.isasync = False


def flow(fn=None, **options):
    if fn is None:
        return lambda wrapped: flow(wrapped, **options)
    return SourceFlow(fn)


class Future:
    def __init__(self, value):
        self.value = value

    def result(self):
        return self.value


class ImmediateTask:
    def __init__(self, fn):
        self.fn = fn

    def submit(self, *args):
        return Future(self.fn(*(arg.result() if isinstance(arg, Future) else arg for arg in args)))


events = []
targets = {
    (str(PATHS["azure_tests"]), 39): 909,
    (str(PATHS["azure_tests"]), 52): 910,
    (str(PATHS["azure_tests"]), 53): 911,
    (str(PATHS["dask_tests"]), 392): 912,
    (str(PATHS["dbt_tests"]), 559): 1091,
}


def trace(frame, event, arg):
    key = frame.f_code.co_filename, frame.f_lineno
    if event == "line" and key in targets:
        value = frame.f_locals["client" if targets[key] in {909, 910, 911} else "result"]
        events.append({"id": targets[key], "type": type(value).__name__, "is_none": value is None})
    return trace


credential_namespace = {"BlobClient": BlobClient, "ContainerClient": ContainerClient}
extract(
    PATHS["credentials"], ["get_blob_client", "get_container_client"],
    credential_namespace, "AzureBlobStorageCredentials",
)


class Credentials:
    get_blob_client = credential_namespace["get_blob_client"]
    get_container_client = credential_namespace["get_container_client"]

    def __init__(self, connection_string):
        self.connection_string = types.SimpleNamespace(get_secret_value=lambda: connection_string)


azure_namespace = {
    "flow": flow, "AzureBlobStorageCredentials": Credentials,
    "BlobClient": BlobClient, "ContainerClient": ContainerClient,
}
extract(PATHS["azure_tests"], ["test_get_blob_container_client", "test_get_blob_client"], azure_namespace)
fixture_namespace = {"pytest": types.SimpleNamespace(fixture=lambda fn: fn)}
extract(PATHS["azure_fixtures"], ["blob_connection_string"], fixture_namespace)
connection_string = fixture_namespace["blob_connection_string"]()

sys.settrace(trace)
try:
    azure_namespace["test_get_blob_container_client"](connection_string)
    azure_namespace["test_get_blob_client"](connection_string)
finally:
    sys.settrace(None)


class NoneCredentials(Credentials):
    def get_blob_client(self, *args):
        return None

    def get_container_client(self, *args):
        return None


azure_namespace["AzureBlobStorageCredentials"] = NoneCredentials
none_controls = []
for name in ("test_get_blob_container_client", "test_get_blob_client"):
    try:
        azure_namespace[name](connection_string)
    except AssertionError:
        none_controls.append(name)
    else:
        raise AssertionError(f"{name} unexpectedly accepted None")
assert not isinstance(None, ContainerClient) and not isinstance(None, BlobClient)

dask_namespace = {"flow": flow, "task": ImmediateTask, "dd": dd, "pd": pd}
extract(PATHS["dask_tests"], ["test_successful_dataframe_flow_run"], dask_namespace, "TestDaskTaskRunner")
sys.settrace(trace)
try:
    asyncio.run(dask_namespace["test_successful_dataframe_flow_run"](None, object()))
finally:
    sys.settrace(None)

package("prefect_dbt")
package("prefect_dbt.core")
runner_module = package("prefect_dbt.core.runner")
runner_namespace = runner_module.__dict__
runner_namespace.update({
    "SETTINGS_CONFIG": [],
    "NodeTaskTracker": object,
    "serialize_context": lambda: {},
    "cli": types.SimpleNamespace(commands={"run": types.SimpleNamespace(params=[])}),
    "click": types.SimpleNamespace(Group=type("Group", (), {})),
    "invoke_dbt": lambda runner, args: runner.invoke(args),
    "kwargs_to_args": lambda kwargs, args: args,
})
extract(
    PATHS["dbt_runner"],
    ["invoke", "_invoke_with_hooks", "_extract_run_artifacts", "_determine_invoked_command"],
    runner_namespace,
    "PrefectDbtRunner",
)
dbt_class_mock = Mock()
runner_namespace["dbtRunner"] = dbt_class_mock


class SourceDbtRunner:
    invoke = runner_namespace["invoke"]
    _invoke_with_hooks = runner_namespace["_invoke_with_hooks"]
    _extract_run_artifacts = staticmethod(runner_namespace["_extract_run_artifacts"])
    _determine_invoked_command = staticmethod(runner_namespace["_determine_invoked_command"])

    def __init__(self):
        self.settings = types.SimpleNamespace(resolve_profiles_yml=lambda: nullcontext("/profiles/dir"))
        self._force_nodes_as_tasks = False
        self._disable_callbacks = False
        self._dbt_hooks = {"post_model": []}
        self._event_queue = None
        self.raise_on_failure = True
        self.log_level = types.SimpleNamespace(value="info")
        self.profiles_dir = "/profiles/dir"

    def _create_unified_callback(self, *args, **kwargs):
        return lambda event: None

    def _stringified_setting_value(self, name):
        return name

    def _has_dbt_hooks(self):
        return False


dbt_test_namespace = {"flow": flow, "PrefectDbtRunner": SourceDbtRunner, "Mock": Mock, "patch": patch}
extract(
    PATHS["dbt_tests"], ["test_invoke_with_callbacks_in_flow_context"], dbt_test_namespace,
    "TestPrefectDbtRunnerInvoke",
)
sys.settrace(trace)
try:
    dbt_test_namespace["test_invoke_with_callbacks_in_flow_context"](None, dbt_class_mock, Mock())
finally:
    sys.settrace(None)

assert {event["id"] for event in events} == set(targets.values())
assert len(events) == 5 and not any(event["is_none"] for event in events)
assert len(none_controls) == 2
assert dbt_class_mock.call_count == 1 and len(dbt_class_mock.call_args.kwargs["callbacks"]) == 1
output = {
    "python": sys.version,
    "project_revision": "6bc6ba28868ca67d99d42329361fbda60cdbe85a",
    "source_sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in PATHS.items()},
    "dependency_versions": {
        "azure-storage-blob": version("azure-storage-blob"),
        "aiohttp": version("aiohttp"),
        "dask": dask.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
    },
    "test_cases": ["test_get_blob_container_client", "test_get_blob_client",
                   "test_successful_dataframe_flow_run", "test_invoke_with_callbacks_in_flow_context"],
    "target_visits": events,
    "flow_result_types": flow_returns,
    "guard_rejects_none": none_controls,
    "dbt_mock_callbacks": len(dbt_class_mock.call_args.kwargs["callbacks"]),
    "limitations": [
        "Original Flow.__call__ is source-extracted, but the flow engine directly invokes the function.",
        "Azure credential methods are source-extracted with a synthetic credential receiver; actual Azure SDK client constructors use the original fake connection string, with no network request.",
        "Dask and pandas are real, but task submission runs immediately instead of using a Prefect Dask runner or cluster.",
        "The original dbt invoke and _invoke_with_hooks methods run with synthetic settings, context, CLI and a mocked dbt runner; dbt and a Prefect server do not run.",
        "Azure and Dask were installed in session scratch because the primer environment lacks them; its static input remains unchanged.",
    ],
}
path = HERE / "prefect-remaining-flow-runtime.json"
path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Validated", sorted(event["id"] for event in events), "using", output["dependency_versions"])
