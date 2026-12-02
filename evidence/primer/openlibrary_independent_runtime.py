import json
import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
assert Path(sys.path[0]).resolve() == here
sys.path.pop(0)
coordinator = Path(
    r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files"
)
source = coordinator / "openlibrary_typed_dict_runtime.py"
original_output = coordinator / "openlibrary-typed-dict-runtime.json"
independent_output = here / "openlibrary-independent-runtime.json"
original_write = Path.write_text


def redirect(path, *args, **kwargs):
    assert path == original_output, path
    return original_write(independent_output, *args, **kwargs)


Path.write_text = redirect
try:
    runpy.run_path(str(source), run_name="__main__")
finally:
    Path.write_text = original_write
saved = json.loads(original_output.read_text(encoding="utf-8"))
observed = json.loads(independent_output.read_text(encoding="utf-8"))
assert observed == saved
print("Independent runtime matches coordinator's complete saved observations.")
