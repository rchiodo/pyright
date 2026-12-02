import hashlib
import importlib.util
import inspect
import json
import subprocess
import sys
from pathlib import Path


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
project = sys.argv[1]
assert project in ("werkzeug", "jinja")
ROOT = Path(r"Q:\src\primer-cmp\base\projects") / project
sys.path.insert(0, str(ROOT / "src"))
if project == "werkzeug":
    from werkzeug.wrappers import Request

    target = ROOT / "src" / "werkzeug" / "wrappers" / "request.py"
    witness_path = HERE / "werkzeug_get_data_callable_witness.py"
    request = Request.from_values(method="POST", data=b"Hello")
    default = request.get_data()
    explicit = request.get_data(as_text=True)
    instance = request
    import_path = Path(inspect.getfile(Request)).resolve()
    assert default == b"Hello" and explicit == "Hello"
else:
    from jinja2 import Environment

    target = ROOT / "src" / "jinja2" / "environment.py"
    witness_path = HERE / "jinja_compile_callable_witness.py"
    environment = Environment()
    default = environment.compile("Hello {{ name }}")
    explicit = environment.compile("Hello {{ name }}", raw=True)
    instance = environment
    import_path = Path(inspect.getfile(Environment)).resolve()
    assert type(default).__name__ == "code" and isinstance(explicit, str)
assert import_path == target.resolve(), (import_path, target)
digest = hashlib.sha256(target.read_bytes()).hexdigest()
revision = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
status = subprocess.check_output(["git", "-C", str(ROOT), "--no-pager", "status", "--short"], text=True)
assert not status
spec = importlib.util.spec_from_file_location(f"{project}_callable_witness", witness_path)
assert spec and spec.loader
witness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(witness)
try:
    witness.bad_consumer(instance)
except Exception as error:
    failure = {"type": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("Callable consumer unexpectedly succeeded")
assert failure["type"] == "AttributeError"
assert hashlib.sha256(target.read_bytes()).hexdigest() == digest
assert not subprocess.check_output(["git", "-C", str(ROOT), "--no-pager", "status", "--short"], text=True)
result = {
    "project": project, "python": sys.version, "executable": sys.executable,
    "fixture_revision": revision, "fixture_status": status, "source": str(target),
    "source_sha256": digest, "witness": str(witness_path),
    "witness_sha256": hashlib.sha256(witness_path.read_bytes()).hexdigest(),
    "default_type": f"{type(default).__module__}.{type(default).__qualname__}",
    "explicit_true_type": f"{type(explicit).__module__}.{type(explicit).__qualname__}",
    "consumer_failure": failure,
}
path = HERE / f"{project}-overload-runtime.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("saved", path, failure)
