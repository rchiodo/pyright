import ast
import importlib.metadata
import json
from pathlib import Path
import sys
from typing import Callable


target = Path(sys.argv[1])
sys.path.insert(0, str(target))
import pymysql

project = Path(r"Q:\src\primer-cmp\base\projects\dd-trace-py")
source = project / r"tests\appsec\integrations\fixtures\patch_sanitizers.py"
tree = ast.parse(source.read_text(encoding="utf-8"))
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "pymysql_escape_string")
namespace = {"Callable": Callable}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), namespace)

connection = pymysql.connect(user="test", password="test", host="localhost", database="test", defer_connect=True)
connection.server_status = 0
namespace["get_pymysql_connection"] = lambda: connection
sql = "'; DROP TABLE users; --"
result = namespace["pymysql_escape_string"](sql)
assert result == "a-\\'; DROP TABLE users; --"
private = getattr(connection, "_escape_string", None)
has_public = hasattr(connection, "escape_string")
assert bool(private) != has_public
try:
    public_result = connection.escape_string("test'")
except AttributeError as error:
    public_result = None
    public_error = str(error)
else:
    assert public_result == "test\\'"
    public_error = None
escape = private or connection.escape_string
try:
    escape(b"bytes")
except TypeError as error:
    bytes_error = str(error)
else:
    raise AssertionError("the escape method unexpectedly accepted bytes")
mutated_connection_error = None
if private:
    connection._escape_string = None
    try:
        namespace["pymysql_escape_string"](sql)
    except AttributeError as error:
        mutated_connection_error = str(error)
    else:
        raise AssertionError("a connection missing both usable escape methods unexpectedly succeeded")
    finally:
        del connection._escape_string
namespace["get_pymysql_connection"] = lambda: object()
try:
    namespace["pymysql_escape_string"](sql)
except AttributeError as error:
    no_method_error = str(error)
else:
    raise AssertionError("an unsupported connection without either escape method unexpectedly succeeded")
print(json.dumps({
    "python": sys.version,
    "version": importlib.metadata.version("PyMySQL"),
    "module": pymysql.__file__,
    "private_escape_present_and_truthy": bool(private),
    "public_escape_present": has_public,
    "direct_public_result": public_result,
    "direct_public_error": public_error,
    "original_source_result": result,
    "bytes_control_error": bytes_error,
    "mutated_connection_error": mutated_connection_error,
    "unsupported_object_error": no_method_error,
}, indent=2))
