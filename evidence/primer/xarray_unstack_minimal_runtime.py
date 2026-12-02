from importlib.metadata import EntryPoint
import json
import os
from pathlib import Path
import runpy
import sys

import xarray.namedarray.parallelcompat as parallelcompat


HERE = Path(__file__).resolve().parent
SOURCE = Path(r"Q:\src\primer-cmp\base\projects\xarray\xarray\core\variable.py")
original = parallelcompat.entry_points


def source_entry_points(**kwargs):
    found = list(original(**kwargs))
    if kwargs.get("group") == "xarray.chunkmanagers" and not any(item.name == "dask" for item in found):
        found.append(EntryPoint(name="dask", value="xarray.namedarray.daskmanager:DaskManager", group=kwargs["group"]))
    return found


parallelcompat.entry_points = source_entry_points
parallelcompat.list_chunkmanagers.cache_clear()
observations = []


def trace(frame, event, result):
    if os.path.normcase(frame.f_code.co_filename) == os.path.normcase(str(SOURCE)):
        if event == "line" and frame.f_lineno == 1886:
            data = frame.f_locals["data"]
            try:
                data.__copilot_missing_unstack_method__()
            except AttributeError as error:
                observations.append({"type": type(data).__qualname__, "error": str(error)})
            else:
                raise AssertionError("Expected nonexistent-method lookup to fail")
        return trace
    return None


sys.settrace(trace)
try:
    runpy.run_path(str(HERE / "xarray_unstack_minimal.py"))
finally:
    sys.settrace(None)
assert observations and all(item["type"] == "ndarray" for item in observations)
(HERE / "xarray-unstack-minimal-runtime.json").write_text(
    json.dumps({"python": sys.version, "observations": observations}, indent=2) + "\n", encoding="utf-8"
)
print("Minimal unstack reaches the site with an ndarray; the injected lookup raises AttributeError.")
