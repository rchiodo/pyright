import hashlib
import json
import os
from pathlib import Path
import sys
import types


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
TEST_PRODUCTS = ROOT / r"sympy\concrete\tests\test_products.py"
PRODUCTS = ROOT / r"sympy\concrete\products.py"
RECURRENCE = ROOT / r"sympy\solvers\recurr.py"
TEST_RECURRENCE = ROOT / r"sympy\solvers\tests\test_recurr.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import Basic, Expr, Function, Product, factorial, product, simplify, symbols


events = []


def describe(value):
    return {
        "type": f"{type(value).__module__}.{type(value).__qualname__}",
        "value": str(value)[:300],
        "is_expr": isinstance(value, Expr),
        "is_product": isinstance(value, Product),
    }


def line_trace(frame, event, _):
    if event != "line":
        return line_trace
    path = frame.f_code.co_filename.casefold()
    line = frame.f_lineno
    if path == str(TEST_PRODUCTS).casefold() and line in (69, 101, 158):
        names = ("S1", "S2") if line in (69, 101) else ("S2", "S3")
        events.append({"site": f"test_products:{line}", "values": {n: describe(frame.f_locals[n]) for n in names}})
    elif path == str(PRODUCTS).casefold() and line == 283 and "f" in frame.f_locals:
        events.append({"site": "products:283", "values": {"f": describe(frame.f_locals["f"])}})
    elif path == str(RECURRENCE).casefold() and line == 662 and "K" in frame.f_locals:
        events.append({"site": "recurr:662", "values": {"K": describe(frame.f_locals["K"])}})
    return line_trace


def trace_calls(frame, event, _):
    if event != "call":
        return None
    path = frame.f_code.co_filename.casefold()
    name = frame.f_code.co_name
    if (
        (path == str(TEST_PRODUCTS).casefold() and name in ("test_karr_convention", "test_the_product"))
        or (path == str(PRODUCTS).casefold() and name == "doit")
        or (path == str(RECURRENCE).casefold() and name == "rsolve_hyper")
    ):
        return line_trace
    return None


tests = [
    str(TEST_PRODUCTS) + "::test_karr_convention",
    str(TEST_PRODUCTS) + "::test_karr_proposition_2b",
    str(TEST_RECURRENCE) + "::test_rsolve_hyper",
]
sys.settrace(trace_calls)
try:
    status = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert status == 0
assert all(any(e["site"] == f"test_products:{line}" for e in events) for line in (69, 101, 158))
assert any(e["site"] == "products:283" for e in events)

i, n = symbols("i n", integer=True)
f = Function("f")
unevaluated = product(f(i), (i, 1, n))
assert type(unevaluated) is Product
factorial_product = product(factorial(i**2), (i, 1, n))
assert type(factorial_product) is Product and factorial_product.has(factorial)
assert simplify(factorial_product) == factorial_product
assert i * n
invalid = {}
for label, operation in {
    "expr_times_basic": lambda: i * Basic(),
    "expr_times_tuple": lambda: i * (1, 2),
    "basic_times_tuple": lambda: Basic() * (1, 2),
    "tuple_times_tuple": lambda: (1, 2) * (1, 2),
}.items():
    try:
        operation()
    except TypeError as error:
        invalid[label] = f"{type(error).__name__}: {error}"
    else:
        raise AssertionError(f"{label} unexpectedly succeeded")

result = {
    "python": sys.version,
    "executable": sys.executable,
    "tests": tests,
    "pytest_exit_code": int(status),
    "source_sha256": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (PRODUCTS, TEST_PRODUCTS, RECURRENCE, TEST_RECURRENCE)},
    "events": events,
    "unevaluated_product": describe(unevaluated),
    "constructed_factorial_product": describe(factorial_product),
    "invalid_controls": invalid,
    "limitations": [
        "Only three original tests ran, with synthetic generated version metadata.",
        "The direct invalid controls test concrete operand instances, not all symbolic subclasses.",
        "The constructed factorial Product reaches the same consumer shape but was not shown in rsolve_hyper.",
        "A module-level product result is a base Product here; a generic subclass return is a separate contract.",
    ],
}
(HERE / "sympy-product-messages-runtime.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Saved", len(events), "original-site events")
