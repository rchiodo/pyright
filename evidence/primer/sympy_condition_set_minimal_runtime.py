import json
from pathlib import Path
import runpy
import sys
import types


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\sets\conditionset.py"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
events = []


def trace(frame, event, result):
    if frame.f_code.co_filename.casefold() == str(SOURCE).casefold() and frame.f_code.co_name == "__new__":
        if event == "line" and frame.f_lineno == 167:
            replaced = frame.f_locals["condition"].xreplace(frame.f_locals["reps"])
            events.append({"type": f"{type(replaced).__module__}.{type(replaced).__qualname__}", "value": str(replaced)})
        return trace
    return None


sys.settrace(trace)
try:
    scope = runpy.run_path(str(HERE / "sympy_condition_set_minimal.py"))
finally:
    sys.settrace(None)
assert events
output = {"python": sys.version, "result": str(scope["result"]), "site_events": events}
(HERE / "sympy-condition-set-minimal-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print(output)
