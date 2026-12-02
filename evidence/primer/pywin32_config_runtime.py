import hashlib
import importlib.util
import io
import json
import marshal
import os
import stat
import subprocess
import sys
import types
from pathlib import Path

here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\pywin32")
target = project / "pythonwin" / "pywin" / "scintilla" / "config.py"
source_hash = hashlib.sha256(target.read_bytes()).hexdigest()
revision = subprocess.check_output(["git", "-C", str(project), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(project), "--no-pager", "status", "--short"], text=True)
sys.path.insert(0, str(project / "pythonwin"))
sys.dont_write_bytecode = True
win32api = types.ModuleType("win32api")
win32api.GetKeyboardLayoutName = lambda: "fake-layout"
keycodes = types.ModuleType("pywin.scintilla.keycodes")
keycodes.parse_key_name = lambda name: (65, 0)
keycodes.make_key_name = lambda code, flags: "fake-key"
sys.modules["win32api"] = win32api
sys.modules["pywin.scintilla.keycodes"] = keycodes
from pywin.scintilla import config

assert Path(config.__file__).resolve() == target.resolve()


class Bindings:
    def __init__(self):
        self.keymaps = []

    def update_keymap(self, keymap):
        self.keymaps.append(keymap.copy())


class Idle:
    def __init__(self):
        self.loaded = []

    def IDLEExtension(self, ext):
        self.loaded.append(ext)


class Editor:
    def __init__(self):
        self.bindings = Bindings()
        self.idle = Idle()


hits = []


def trace(frame, event, arg):
    if event == "line" and Path(frame.f_code.co_filename).resolve() == target.resolve():
        if frame.f_lineno in (117, 208, 292, 306):
            hits.append(frame.f_lineno)
    return trace


def invoke(label, function, expected_exception=None):
    hits.clear()
    sys.settrace(trace)
    try:
        function()
    except AttributeError as exc:
        if expected_exception != "AttributeError":
            raise
        outcome = {"exception": type(exc).__name__, "message": str(exc)}
    else:
        if expected_exception is not None:
            raise AssertionError(f"{label} did not raise {expected_exception}")
        outcome = {"exception": None}
    finally:
        sys.settrace(None)
    outcome["target_lines"] = list(hits)
    return outcome


def configured(with_idle):
    text = ("[IDLE Extensions]\nAlpha\n" if with_idle else "") + "[Keys]\nCtrl+A=SelectAll\n"
    manager = config.ConfigManager(io.StringIO(text))
    assert manager.last_error is None and manager.cache["keys"] == {"": {(65, 0): "SelectAll"}}
    return manager


out = {
    "python": sys.version, "executable": sys.executable, "fixture_revision": revision,
    "fixture_status": status, "target": str(target), "source_sha256": source_hash,
    "execution": "Original config module with fake win32api and keycodes, synthetic config/editor; not Pythonwin GUI.",
    "cases": {},
}
for with_idle in (False, True):
    name = "parsed_with_idle" if with_idle else "parsed_without_idle"
    box = {}

    def run_valid():
        manager = configured(with_idle)
        editor = Editor()
        manager.configure(editor)
        assert editor.bindings.keymaps == [{(65, 0): "SelectAll"}]
        assert editor.idle.loaded == (["Alpha"] if with_idle else [])
        box["cache"] = manager.cache

    out["cases"][name] = invoke(name, run_valid)
    assert {208, 292, 306} <= set(out["cases"][name]["target_lines"])
    out["cases"][name]["cache_keys"] = sorted(box["cache"])

manager = configured(True)
manager.cache["idle extensions"] = None
out["cases"]["mutated_idle_none"] = invoke(
    "mutated_idle_none", lambda: manager.configure(Editor()), "AttributeError"
)
assert out["cases"]["mutated_idle_none"]["target_lines"] == [208]
manager = configured(True)
manager.cache["keys"] = None
out["cases"]["mutated_keys_none"] = invoke(
    "mutated_keys_none", lambda: manager._load_keys("", io.StringIO("Ctrl+A=SelectAll\n"), 0), "AttributeError"
)
assert out["cases"]["mutated_keys_none"]["target_lines"] == [292]

fixture = here / "pywin32-config-fixture"
fixture.mkdir(exist_ok=True)
valid_file = fixture / "valid.cfg"
valid_cache = fixture / "valid.cfc"
valid_file.write_text("[IDLE Extensions]\nAlpha\n[Keys]\nCtrl+A=SelectAll\n", encoding="utf-8")
if valid_cache.exists():
    valid_cache.unlink()
config.find_config_file = lambda name: str(valid_file)
parsed = config.ConfigManager("valid")
assert parsed.last_error is None and valid_cache.is_file()
assert parsed.get_data("missing", {}) == {}


def load_valid_cache():
    cached_manager = config.ConfigManager("valid")
    assert cached_manager.cache == parsed.cache and cached_manager.last_error is None
    editor = Editor()
    cached_manager.configure(editor)
    assert editor.bindings.keymaps == [{(65, 0): "SelectAll"}] and editor.idle.loaded == ["Alpha"]


out["cases"]["generated_valid_compiled_cache"] = invoke("generated_valid_compiled_cache", load_valid_cache)
assert {117, 208} <= set(out["cases"]["generated_valid_compiled_cache"]["target_lines"])

config_file = fixture / "synthetic.cfg"
cache_file = fixture / "synthetic.cfc"
config_file.write_text("[Keys]\nCtrl+A=SelectAll\n", encoding="utf-8")
file_stat = os.stat(config_file)
with cache_file.open("wb") as stream:
    for item in (
        config.compiled_config_version, "fake-layout", importlib.util.MAGIC_NUMBER,
        file_stat[stat.ST_SIZE], file_stat[stat.ST_MTIME],
        {"keys": {"": {(65, 0): "SelectAll"}}, "idle extensions": None},
    ):
        marshal.dump(item, stream)
config.find_config_file = lambda name: str(config_file)
cached = config.ConfigManager("synthetic")
assert cached.cache["idle extensions"] is None and cached.last_error is None
out["cases"]["constructed_compiled_none"] = invoke(
    "constructed_compiled_none", lambda: cached.configure(Editor()), "AttributeError"
)
assert out["cases"]["constructed_compiled_none"]["target_lines"] == [208]
out["constructed_compiled_cache"] = str(cache_file)
assert hashlib.sha256(target.read_bytes()).hexdigest() == source_hash
assert subprocess.check_output(["git", "-C", str(project), "--no-pager", "status", "--short"], text=True) == status
(here / "pywin32-config-runtime.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print("Verified parsed configurations and constructed None-valued cache paths.")
