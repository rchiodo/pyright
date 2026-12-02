import ast
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile


state = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\pandera")
yaml_site = Path(r"C:\Users\rchiodo\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages")
sys.path.insert(0, str(yaml_site))
import yaml


outputs = {}
for group in ("pandas", "polars"):
    source = project / "pandera" / "io" / f"{group}_io.py"
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "to_yaml")
    calls = []

    def serialize_schema(schema, **kwargs):
        calls.append({"schema": schema, "kwargs": kwargs})
        return {"schema": schema, "minimal": kwargs.get("minimal")}

    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    namespace = {"Path": Path, "serialize_schema": serialize_schema}
    module = ast.fix_missing_locations(ast.Module(body=[future, function], type_ignores=[]))
    exec(compile(module, str(source), "exec"), namespace)
    to_yaml = namespace["to_yaml"]
    expected = {"schema": "fixture", "minimal": True}
    default = to_yaml("fixture", minimal=True)
    assert isinstance(default, str) and yaml.safe_load(default) == expected
    explicit_none = to_yaml("fixture", stream=None, minimal=True)
    assert isinstance(explicit_none, str) and yaml.safe_load(explicit_none) == expected
    stream = StringIO()
    stream_result = to_yaml("fixture", stream=stream, minimal=True)
    assert stream_result is None and yaml.safe_load(stream.getvalue()) == expected
    try:
        stream_result.lower()
    except AttributeError as error:
        stream_error = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError("A file-like target unexpectedly returned a string")
    with tempfile.TemporaryDirectory(prefix="pandera-yaml-", dir=state) as directory:
        output_path = Path(directory) / "schema.yaml"
        file_result = to_yaml("fixture", stream=output_path, minimal=True)
        assert file_result is None and yaml.safe_load(output_path.read_text(encoding="utf-8")) == expected
    outputs[group] = {
        "default": default,
        "explicit_none": explicit_none,
        "stream_result": stream_result,
        "path_result": file_result,
        "invalid_stream_consumer": stream_error,
        "serialization_calls": calls,
    }

output = {
    "fixture": str(project),
    "python": sys.version,
    "pyyaml_version": yaml.__version__,
    "pyyaml_file": str(Path(yaml.__file__).resolve()),
    "pyyaml_libyaml": yaml.__with_libyaml__,
    "outputs": outputs,
    "limitations": [
        "Only each complete original to_yaml function is source-extracted; serialize_schema is a test double, and original Pandera tests and full imports did not run.",
        "The primer venv lacks PyYAML; runtime uses the existing PyYAML 6.0.3 pure-Python package from the system Python installation with Python 3.11.15.",
        "These controls check the return shape for default, file-like and path destinations; they do not prove all schema serializers succeed.",
    ],
}
(state / "pandera-yaml-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Both original YAML functions return str with no stream and None for file-like and path streams.")
