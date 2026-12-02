import copy
import importlib
import io
import json
import marshal
from contextlib import contextmanager
from pathlib import Path
import pstats
import sys
import types


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\manticore")
package = project / "manticore"
for name, path in (
    ("manticore", package),
    ("manticore.core", package / "core"),
    ("manticore.utils", package / "utils"),
):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
smtlib = types.ModuleType("manticore.core.smtlib")
smtlib.issymbolic = lambda value: False
sys.modules[smtlib.__name__] = smtlib
plugin = importlib.import_module("manticore.core.plugin")
assert Path(plugin.__file__).resolve() == (package / r"core\plugin.py").resolve()


class Context:
    def __init__(self):
        self.data = {}

    @contextmanager
    def locked_context(self, key=None, value_type=list):
        yield self.data if key is None else self.data.setdefault(key, value_type())


profiler = plugin.Profiler()
profiler.manticore = Context()
for worker in (1, 2):
    profiler.will_start_worker_callback(worker)
    assert sum(i * i for i in range(100)) == 328350
    profiler.did_terminate_worker_callback(worker)

observed = []


def trace(frame, event, arg):
    if event == "line" and frame.f_code.co_filename.lower() == str(package / r"core\plugin.py").lower():
        if frame.f_lineno in (327, 329):
            stat = frame.f_locals["stat"]
            assert callable(stat.create_stats) and isinstance(stat.stats, dict)
            observed.append((frame.f_lineno, type(stat).__qualname__))
    return trace


sys.settrace(trace)
try:
    result = profiler.get_profiling_data()
finally:
    sys.settrace(None)
assert [line for line, _ in observed] == [327, 329]
source_stats = profiler.manticore.data["_profiling_stats"]
expected = copy.deepcopy(dict(source_stats[1]))
for function, stat in dict(source_stats[2]).items():
    expected[function] = pstats.add_func_stats(expected[function], stat) if function in expected else stat
assert result.stats == expected
stream = io.BytesIO()
profiler.save_profiling_data(stream)
assert marshal.loads(stream.getvalue()) == expected
payload = {
    "python": sys.version, "events": observed, "merged_entries": len(expected),
    "combined_stats_match": True, "marshal_roundtrip_matches": True,
    "limitations": [
        "Loaded the unchanged plugin module with package initialization bypassed and unrelated smtlib stubbed.",
        "Used an in-memory locked_context, not a full native Manticore instance.",
    ],
}
(here / "manticore-pstats-independent-runtime.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("Actual profiler merged two independently produced statistics and serialized them correctly.")
