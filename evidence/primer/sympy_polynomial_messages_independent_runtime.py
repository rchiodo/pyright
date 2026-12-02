import hashlib
import json
import os
from pathlib import Path
import sys
import types


ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
POLY_SOURCE = ROOT / r"sympy\polys\polyclasses.py"
UTILITY_TEST = ROOT / r"sympy\polys\numberfields\tests\test_utilities.py"
POLY_TEST = ROOT / r"sympy\polys\tests\test_polyclasses.py"
TOOLS_TEST = ROOT / r"sympy\polys\tests\test_polytools.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy.external.gmpy import GROUND_TYPES
from sympy.polys.densebasic import _dmp
from sympy.polys.domains import QQ, ZZ
from sympy.polys.polyclasses import DMP, DMP_Python

events = []
active_case = None
expected_lines = {1631, 1795, 1805, 1815}


def type_name(value):
    return f"{type(value).__module__}.{type(value).__qualname__}"


def leaves(value):
    if not isinstance(value, list):
        return [type_name(value)]
    return [leaf for item in value for leaf in leaves(item)]


def test_name(frame):
    while frame is not None:
        if (
            frame.f_code.co_filename.casefold()
            in {str(UTILITY_TEST).casefold(), str(POLY_TEST).casefold(), str(TOOLS_TEST).casefold()}
            and frame.f_code.co_name.startswith("test_")
        ):
            return frame.f_code.co_name
        frame = frame.f_back
    return active_case


def trace_utility_line(frame, event, result):
    if event == "line" and frame.f_lineno == 38 and "c" in frame.f_locals:
        value = frame.f_locals["c"]
        modulus = frame.f_locals["m"]
        events.append(
            {
                "kind": "coefficient",
                "case": test_name(frame.f_back),
                "type": type_name(value),
                "value": str(value),
                "modulus": modulus,
                "remainder": str(value % modulus),
            }
        )
    return trace_utility_line


def trace_calls(frame, event, result):
    if event != "call":
        return None
    filename = frame.f_code.co_filename.casefold()
    if filename == str(POLY_SOURCE).casefold() and frame.f_code.co_firstlineno == 1406:
        caller = frame.f_back
        if caller.f_lineno in expected_lines and caller.f_code.co_filename.casefold() == filename:
            owner = frame.f_locals["f"]
            representation = frame.f_locals["rep"]
            DMP._validate_args(representation, owner.dom, owner.lev)
            events.append(
                {
                    "kind": "representation",
                    "case": test_name(caller),
                    "line": caller.f_lineno,
                    "owner_type": type_name(owner),
                    "level": owner.lev,
                    "domain": str(owner.dom),
                    "representation_type": type_name(representation),
                    "leaf_types": sorted(set(leaves(representation))),
                    "representation": repr(representation)[:350],
                    "validated": True,
                }
            )
    elif (
        filename == str(UTILITY_TEST).casefold()
        and frame.f_code.co_name == "<listcomp>"
        and frame.f_code.co_firstlineno == 38
    ):
        return trace_utility_line
    return None


tests = [
    str(UTILITY_TEST) + "::test_AlgIntPowers_02",
    str(POLY_TEST) + "::test_DMP_functionality",
    str(TOOLS_TEST) + "::test_Poly_clear_denoms",
    str(TOOLS_TEST) + "::test_sqf",
    str(TOOLS_TEST) + "::test_factor",
]
sys.settrace(trace_calls)
try:
    result = pytest.main(["-q", "-p", "no:cacheprovider", *tests])
finally:
    sys.settrace(None)
assert result == 0, f"Original test run failed: {result}"
print("Original selected tests completed", flush=True)

active_case = "constructed_univariate_and_multivariate"
polynomials = [
    DMP([QQ(1, 2), QQ(1), QQ(1, 2)], QQ),
    DMP([[QQ(1, 2)], [QQ(1), QQ(0)], [QQ(1, 2)]], QQ),
]
assert all(isinstance(poly, DMP_Python) for poly in polynomials)
sys.settrace(trace_calls)
try:
    for poly in polynomials:
        for operation in (poly.clear_denoms, poly.sqf_part, poly.sqf_list, poly.sqf_list_include, poly.factor_list_include):
            operation()
finally:
    sys.settrace(None)

assert any(event["kind"] == "coefficient" and event["case"] == "test_AlgIntPowers_02" for event in events)
for line in expected_lines:
    assert any(event["kind"] == "representation" and event["line"] == line for event in events), line
owner = DMP([ZZ(1), ZZ(-1)], ZZ)
flat = [ZZ(1)]
DMP._validate_args(flat, owner.dom, owner.lev)
assert _dmp(flat) is flat and owner.per(flat).to_list() == flat
try:
    owner.per(ZZ(3)).to_list()
except TypeError as error:
    invalid_control = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Expected the intentionally invalid scalar representation to fail")

output = {
    "sources": {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (POLY_SOURCE, UTILITY_TEST, POLY_TEST, TOOLS_TEST)
    },
    "python": sys.version,
    "executable": sys.executable,
    "ground_types": GROUND_TYPES,
    "pytest_arguments": ["-q", "-p", "no:cacheprovider", *tests],
    "pytest_result": int(result),
    "observations": events,
    "valid_flat_marker_identity": True,
    "invalid_scalar_control": invalid_control,
    "limitations": [
        "The original source and selected tests ran with a synthetic version module for missing generated metadata.",
        "Every recorded representation passed the project's DMP._validate_args for the actual domain and level.",
        "The additional two polynomial instances are constructed controls; original tests are labeled separately.",
        "Observed valid runtime inputs do not establish all possible custom-domain representations.",
    ],
}
target = Path(__file__).parent / "sympy-polynomial-messages-runtime.json"
target.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Traced", len(events), "events; saved", target)
