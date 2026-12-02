import hashlib
import json
import sys
import types
from pathlib import Path


HERE = Path(__file__).parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
SOURCE = ROOT / r"sympy\core\exprtools.py"
LEDGER = Path(
    r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804"
    r"\files\classify\verification.json"
)
SNAPSHOTS = Path(r"Q:\src\primer-cmp\full")
VERSIONS = ("a28cce407", "bd343ad2a", "b57fefae2", "2981f9f1c")
IDS = {1602, 1603, 1604, 1607, 1608, 1612, 1615, 1616}
LINES = {663, 719, 751, 752, 849, 989, 1018}
CONSTRUCTOR_LINES = {595, 596, 600, 602, 640}

sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

from sympy import Mul, symbols
from sympy.core.exprtools import Factors


def describe(mapping):
    return [
        {
            "key": str(key),
            "value": str(value),
            "value_type": f"{type(value).__module__}.{type(value).__qualname__}",
            "is_python_int": isinstance(value, int),
        }
        for key, value in mapping.items()
    ]


records = {
    item["id"]: item
    for item in json.loads(LEDGER.read_text(encoding="utf-8"))
    if item["id"] in IDS
}
assert set(records) == IDS
diagnostic_evidence = {}
for sha in VERSIONS:
    path = SNAPSHOTS / sha / "sympy.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["summary"]["filesAnalyzed"] == 1568
    observed = {}
    for identifier, record in records.items():
        message = record["old"] if sha in VERSIONS[:2] else record["new"]
        matches = [
            item
            for item in data["generalDiagnostics"]
            if item["file"].replace("\\", "/").casefold().endswith(
                "/" + record["file"].casefold()
            )
            and item["range"]["start"]
            == {"line": record["line"] - 1, "character": record["col"] - 1}
            and item["message"] == message
        ]
        assert len(matches) == 1, (sha, identifier, matches)
        observed[str(identifier)] = {
            key: matches[0][key] for key in ("range", "rule", "severity", "message")
        }
    diagnostic_evidence[sha] = {
        "snapshot": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "files_analyzed": data["summary"]["filesAnalyzed"],
        "diagnostics": observed,
    }

x, y, z, t = symbols("x y z t")
expr = x**y * z
commutative, noncommutative = expr.args_cnc()
product = Mul._from_args(commutative)
powers = dict(product.as_powers_dict())
assert isinstance(product, Mul)
assert not noncommutative and powers[x] == y and not isinstance(y, int)
try:
    powers[x].bit_length()
except AttributeError as error:
    integer_consumer_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("A symbolic exponent unexpectedly had int.bit_length")

events = []
action = ""
subjects = {}


def trace(frame, event, result):
    if frame.f_code.co_filename.casefold() != str(SOURCE).casefold():
        return None
    if event != "line" or frame.f_lineno not in LINES | CONSTRUCTOR_LINES:
        return trace
    self = frame.f_locals.get("self")
    if action.startswith("construct"):
        if frame.f_lineno not in CONSTRUCTOR_LINES:
            return trace
    elif all(self is not subject for subject in subjects.values()):
        return trace
    entry = {
        "action": action,
        "function": frame.f_code.co_name,
        "line": frame.f_lineno,
    }
    if isinstance(frame.f_locals.get("factors"), dict):
        entry["local_factors"] = describe(frame.f_locals["factors"])
    if isinstance(getattr(self, "factors", None), dict):
        entry["self_factors"] = describe(self.factors)
    other = frame.f_locals.get("other")
    if isinstance(getattr(other, "factors", None), dict):
        entry["other_factors"] = describe(other.factors)
    events.append(entry)
    return trace


outputs = {}
sys.settrace(trace)
try:
    action = "construct-symbolic-product"
    subjects["product"] = Factors(expr)
    action = "construct-single-symbolic-power"
    subjects["single"] = Factors(x**y)
    action = "construct-other"
    other = Factors(t**2)
    assert subjects["product"].factors[x] == y
    assert subjects["single"].factors[x] == y
    operations = (
        ("is_zero", lambda: subjects["single"].is_zero),
        ("mul", lambda: subjects["product"].mul(other)),
        ("normal", lambda: subjects["product"].normal(other)),
        ("div", lambda: subjects["product"].div(other)),
        ("gcd", lambda: subjects["product"].gcd(other)),
        ("lcm", lambda: subjects["product"].lcm(other)),
    )
    for action, operation in operations:
        outputs[action] = repr(operation())
finally:
    sys.settrace(None)

assert any(
    item["action"] == "construct-symbolic-product"
    and item["line"] == 602
    and any(
        entry["key"] == "x"
        and entry["value"] == "y"
        and not entry["is_python_int"]
        for entry in item.get("local_factors", [])
    )
    for item in events
)
expected = {
    "is_zero": {663},
    "mul": {719},
    "normal": {751, 752},
    "div": {849},
    "gcd": {989},
    "lcm": {1018},
}
for name, lines in expected.items():
    actual = {
        item["line"]
        for item in events
        if item["action"] == name
        and any(
            item.get("self_factors")
            and entry["key"] == "x"
            and entry["value"] == "y"
            and not entry["is_python_int"]
            for entry in item.get("self_factors", [])
        )
    }
    assert lines <= actual, (name, lines, actual)

output = {
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "python": sys.version,
    "executable": sys.executable,
    "full_project_diagnostics": diagnostic_evidence,
    "source_expression": str(expr),
    "actual_product_type": f"{type(product).__module__}.{type(product).__qualname__}",
    "actual_powers": describe(powers),
    "integer_consumer_error": integer_consumer_error,
    "subject_factors": {name: describe(value.factors) for name, value in subjects.items()},
    "method_results": outputs,
    "line_events": events,
    "limits": [
        "Selected original Factors methods run directly with concrete symbolic inputs; this is not the full SymPy test suite.",
        "The pinned source lacks generated sympy._version metadata, so that module is supplied in memory.",
        "The four saved full-project outputs include 1,568 analyzed files each and match the original eight complete primer messages.",
        "The pre-existing warnings remain, and their union still contains Unknown. This probe does not establish a newly suppressed error or prove every possible Factors input follows these paths.",
    ],
}
path = HERE / "sympy-exprtools-symbolic-diagnostics.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Matched eight diagnostics in four full-project snapshots.")
print("Reached all eight locations using original methods and a symbolic exponent.")
print("Saved", path)
