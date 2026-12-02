import json
import os
import runpy
import sys
import traceback
import types
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
ROOT_SOURCE = ROOT / r"sympy\polys\rootconditions.py"
POLY_SOURCE = ROOT / r"sympy\polys\tests\test_polyroots.py"
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import Add, Basic, Poly, symbols
from sympy.core.expr import Expr
from sympy.polys.domains import QQ, RR, ZZ

valid_strict_real = runpy.run_path(str(HERE / "sympy_root_poly_controls.py"))["valid_strict_real"]


root_calls = []
poly_values = []


def name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def trace(frame, event, result):
    source = frame.f_code.co_filename.casefold()
    if source == str(ROOT_SOURCE).casefold() and frame.f_code.co_name == "_dup_routh_hurwitz_fraction_free":
        caller = frame.f_back
        if (
            event == "call"
            and caller is not None
            and caller.f_code.co_filename.casefold() == source
            and caller.f_lineno == 50
        ):
            p = frame.f_locals["p"]
            domain = frame.f_locals["K"]
            root_calls.append({
                "polynomial": [str(item) for item in p],
                "polynomial_types": sorted({name(item) for item in p}),
                "domain_type": name(domain),
                "domain_element_type": name(domain.dtype(1)),
            })
    if (
        source == str(POLY_SOURCE).casefold()
        and frame.f_code.co_name == "<genexpr>"
        and frame.f_lineno == 229
        and event == "line"
        and "i" in frame.f_locals
    ):
        value = frame.f_locals["i"]
        poly_values.append({
            "type": name(value),
            "is_expr": isinstance(value, Expr),
            "is_add": isinstance(value, Add),
            "is_basic": isinstance(value, Basic),
        })
    return trace


tests = [
    str(ROOT / r"sympy\polys\tests\test_polytools.py") + "::test_hurwitz_conditions",
    str(POLY_SOURCE) + "::test_roots_quartic",
]
sys.settrace(trace)
try:
    pytest_result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert pytest_result == 0 and root_calls and poly_values
assert all(value["is_expr"] and value["is_basic"] for value in poly_values)

try:
    valid_strict_real()
except TypeError as error:
    strict_failure = {
        "message": str(error),
        "trace": [{"file": item.filename, "line": item.lineno, "function": item.name}
                  for item in traceback.extract_tb(error.__traceback__)],
    }
else:
    raise AssertionError("Expected the strict real-domain subclass to reject the cleared integer coefficient")
assert any(item["file"].casefold() == str(ROOT_SOURCE).casefold() and item["line"] == 50
           for item in strict_failure["trace"])
x = symbols("x")
ordinary = Poly((x + 1) * (x + 2) * (x + 3), x, domain=RR).hurwitz_conditions()
assert ordinary and all(value > 0 for value in ordinary)
valid_integer = Poly((x + 1) * (x + 2) * (x + 3), x, domain=ZZ).hurwitz_conditions()
valid_rational = Poly((x + 1) * (x + 2) * (x + 3), x, domain=QQ).hurwitz_conditions()
output = {
    "python": sys.version,
    "executable": sys.executable,
    "tests": tests,
    "pytest_exit_code": int(pytest_result),
    "root_calls": root_calls,
    "poly_values": poly_values,
    "strict_real_failure": strict_failure,
    "ordinary_real_result": list(map(str, ordinary)),
    "ordinary_integer_result": list(map(str, valid_integer)),
    "ordinary_rational_result": list(map(str, valid_rational)),
    "limits": [
        "Only two original tests ran, with synthetic generated version metadata.",
        "StrictRealField deliberately enforces its element type; its conversion alias is explicitly set.",
        "Success on selected roots or ordinary RealField inputs does not prove all subclasses or roots safe.",
    ],
}
(HERE / "sympy-root-poly-runtime.json").write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("RUNTIME_JSON=" + json.dumps(output, ensure_ascii=False))
