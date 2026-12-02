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
for group in ("ibis", "pyspark_sql"):
    source = project / "pandera" / "io" / f"{group}_io.py"
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in ("to_yaml", "to_json")
    ]
    assert {node.name for node in functions} == {"to_yaml", "to_json"}
    calls = []

    def serialize_schema(schema, **kwargs):
        calls.append({"schema": schema, "kwargs": kwargs})
        return {"schema": schema, "minimal": kwargs.get("minimal")}

    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    namespace = {"Path": Path, "json": json, "serialize_schema": serialize_schema}
    module = ast.fix_missing_locations(ast.Module(body=[future, *functions], type_ignores=[]))
    exec(compile(module, str(source), "exec"), namespace)
    expected = {"schema": "fixture", "minimal": True}
    outputs[group] = {}
    for format_name in ("yaml", "json"):
        function = namespace[f"to_{format_name}"]
        argument = "stream" if format_name == "yaml" else "target"
        parse = yaml.safe_load if format_name == "yaml" else json.loads
        default = function("fixture", minimal=True)
        assert isinstance(default, str) and parse(default) == expected
        explicit_none = function("fixture", minimal=True, **{argument: None})
        assert isinstance(explicit_none, str) and parse(explicit_none) == expected
        stream = StringIO()
        stream_result = function("fixture", minimal=True, **{argument: stream})
        assert stream_result is None and parse(stream.getvalue()) == expected
        try:
            stream_result.lower()
        except AttributeError as error:
            stream_error = f"{type(error).__name__}: {error}"
        else:
            raise AssertionError("A file-like target unexpectedly returned a string")
        with tempfile.TemporaryDirectory(prefix="pandera-yaml-extra-", dir=state) as directory:
            output_path = Path(directory) / f"schema.{format_name}"
            path_result = function("fixture", minimal=True, **{argument: output_path})
            assert path_result is None and parse(output_path.read_text(encoding="utf-8")) == expected
        outputs[group][format_name] = {
            "default": default,
            "explicit_none": explicit_none,
            "stream_result": stream_result,
            "path_result": path_result,
            "invalid_stream_consumer": stream_error,
        }
    outputs[group]["serialization_calls"] = calls

output = {
    "fixture": str(project),
    "python": sys.version,
    "pyyaml_version": yaml.__version__,
    "pyyaml_file": str(Path(yaml.__file__).resolve()),
    "pyyaml_libyaml": yaml.__with_libyaml__,
    "outputs": outputs,
    "limitations": [
        "Only each complete original to_yaml and to_json function is source-extracted; serialize_schema is a test double, and original Pandera tests and full imports did not run.",
        "The primer venv lacks PyYAML; runtime uses the existing PyYAML 6.0.3 pure-Python package from the system Python installation with Python 3.11.15.",
        "These controls check the return shape for default, file-like and path destinations; they do not prove all schema serializers succeed.",
    ],
}
(state / "pandera-yaml-extra-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Ibis and PySpark YAML and JSON functions return str with no stream and None for file-like and path streams.")
