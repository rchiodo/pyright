import asyncio
from collections.abc import Coroutine
import importlib.util
import json
import logging
import sys
import types
from pathlib import Path


SOURCE = Path(r"Q:\perfbench\projects\homeassistant\homeassistant\util\logging.py")
OUT = Path(__file__).with_name("homeassistant-coroutine-runtime.json")
core = types.ModuleType("homeassistant.core")
core.HassJobType = type("HassJobType", (), {})
core.HomeAssistant = type("HomeAssistant", (), {})
core.callback = lambda function: function
core.get_hassjob_callable_job_type = lambda function: None
sys.modules["homeassistant.core"] = core

spec = importlib.util.spec_from_file_location("homeassistant_logging_probe", SOURCE)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CoroutineWithoutName(Coroutine):
    def __await__(self):
        if False:
            yield
        raise ValueError("inner failure")

    def send(self, value):
        raise ValueError("inner failure")

    def throw(self, typ, val=None, tb=None):
        raise typ if val is None else val

    def close(self):
        pass


async def native_failure():
    raise ValueError("inner failure")


previous_disable = logging.root.manager.disable
logging.disable(logging.CRITICAL)
try:
    assert asyncio.run(module.async_create_catching_coro(native_failure())) is None
    try:
        asyncio.run(module.async_create_catching_coro(CoroutineWithoutName()))
    except AttributeError as error:
        assert "__name__" in str(error)
        custom_error = str(error)
    else:
        raise AssertionError("Expected the error handler to fail on a coroutine without __name__")
finally:
    logging.disable(previous_disable)

OUT.write_text(
    json.dumps(
        {
            "native_coroutine": "inner exception caught",
            "custom_coroutine": custom_error,
            "homeassistant_core_imports": "stubbed for this isolated source execution",
        },
        indent=2,
    ),
    encoding="utf-8",
)
print(f"Custom Coroutine exposes the reported error-handler failure; saved {OUT}")
