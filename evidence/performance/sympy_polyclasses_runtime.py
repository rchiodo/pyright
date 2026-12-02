import importlib.util
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
classes_file = project / "sympy" / "polys" / "polyclasses.py"
test_file = project / "sympy" / "polys" / "tests" / "test_polyclasses.py"
version = types.ModuleType("sympy._version")
version.__version__ = "0+primer"
version.__commit_id__ = None
sys.modules["sympy._version"] = version
sys.path.insert(0, str(project))

from sympy.polys.domains import QQ, ZZ
from sympy.polys.densebasic import _dmp
from sympy.polys.polyclasses import DMP, DMP_Python


spec = importlib.util.spec_from_file_location("primer_sympy_polyclasses_tests", test_file)
assert spec is not None and spec.loader is not None
tests = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tests)

hits = {1671: [], 1691: []}
subresultants = []
case = None


def original_test_line(frame):
    while frame:
        if frame.f_code.co_filename == str(test_file):
            return frame.f_lineno
        frame = frame.f_back
    return None


def describe_rep(rep, dom, lev):
    DMP._validate_args(rep, dom, lev)
    return {"repr": repr(rep)[:1000], "level": lev, "type": type(rep).__name__}


def trace(frame, event, result):
    if frame.f_code.co_filename != str(classes_file):
        return trace
    if event == "line" and frame.f_lineno == 1671 and frame.f_code.co_name == "_subresultants":
        f = frame.f_locals["f"]
        raw = frame.f_locals["R"]
        hits[1671].append(
            {
                "case": case,
                "original_test_line": original_test_line(frame),
                "input_level": f.lev,
                "domain": str(f.dom),
                "representations": [describe_rep(rep, f.dom, f.lev) for rep in raw],
            }
        )
    elif event == "return" and frame.f_lineno == 1671 and frame.f_code.co_name == "_subresultants":
        f = frame.f_locals["f"]
        assert all(isinstance(item, DMP_Python) for item in result)
        subresultants.append(
            {
                "case": case,
                "result_representations": [
                    describe_rep(item.to_list(), f.dom, f.lev) for item in result
                ],
            }
        )
    elif event == "line" and frame.f_lineno == 1691 and frame.f_code.co_name == "discriminant":
        f = frame.f_locals["f"]
        value = frame.f_locals["res"]
        hits[1691].append(
            {
                "case": case,
                "original_test_line": original_test_line(frame),
                "input_level": f.lev,
                "domain": str(f.dom),
                "returned_representation": describe_rep(value, f.dom, f.lev - 1),
            }
        )
    return trace


sys.settrace(trace)
try:
    case = "original_test_DMP_functionality"
    tests.test_DMP_functionality()

    case = "constructed_univariate_subresultants"
    u = DMP([ZZ(1), ZZ(0), ZZ(-1)], ZZ)
    v = DMP([ZZ(1), ZZ(-1)], ZZ)
    univariate_subresultants = u.subresultants(v)

    case = "constructed_multivariate_subresultants"
    f = DMP([[QQ(1)], [QQ(1), QQ(0)], [QQ(1)]], QQ)
    g = DMP([[QQ(1)], [QQ(0), QQ(1)]], QQ)
    multivariate_subresultants = f.subresultants(g)

    case = "constructed_bivariate_discriminant"
    discriminant = f.discriminant()
    assert discriminant == DMP([QQ(1), QQ(0), QQ(-4)], QQ)

    case = "constructed_trivariate_discriminant"
    h = DMP([[[ZZ(1)]], [[ZZ(1)], []], [[ZZ(1), ZZ(0)]]], ZZ)
    trivariate_discriminant = h.discriminant()
    assert isinstance(trivariate_discriminant, DMP)
    assert trivariate_discriminant.lev == 1
    assert trivariate_discriminant.to_list() == [[ZZ(1)], [], [ZZ(-4), ZZ(0)]]

    case = "constructed_univariate_discriminant"
    univariate_discriminant = u.discriminant()
    assert univariate_discriminant == ZZ(4)
finally:
    sys.settrace(None)

assert hits[1671] and hits[1691]
assert any(item["case"] == "original_test_DMP_functionality" for item in hits[1671])
assert not any(item["case"] == "original_test_DMP_functionality" for item in hits[1691])
assert len(univariate_subresultants) >= 2 and len(multivariate_subresultants) >= 2

raw_univariate = [ZZ.one]
assert _dmp(raw_univariate) is raw_univariate
assert u.per(raw_univariate) == u.per(_dmp(raw_univariate))
valid_univariate = describe_rep(raw_univariate, ZZ, 0)

bad = u.new(ZZ(3), ZZ, 0)
try:
    bad.to_list()
except TypeError as error:
    bad_control = {"error": f"{type(error).__name__}: {error}"}
else:
    raise AssertionError("Expected the intentionally invalid scalar representation to fail")

output = state / "sympy-polyclasses-runtime.json"
output.write_text(
    json.dumps(
        {
            "passing_original_tests": ["test_DMP_functionality"],
            "line_hits": hits,
            "subresultant_output_representations": subresultants,
            "univariate_discriminant": {
                "type": type(univariate_discriminant).__name__,
                "repr": repr(univariate_discriminant),
                "new_call_reached": any(
                    item["case"] == "constructed_univariate_discriminant"
                    for item in hits[1691]
                ),
            },
            "valid_univariate_representation_control": valid_univariate,
            "invalid_scalar_representation_control": bad_control,
            "scope_and_limits": [
                "The original test_DMP_functionality runs unchanged and reaches line 1671. It only computes a univariate discriminant and does not reach line 1691.",
                "Additional level-zero, level-one, and level-two controls are constructed separately. DMP._validate_args checks every recorded dense representation against its actual domain and level.",
                "The dmp type alias models recursively nested lists and does not encode the scalar-leaf case or correlate level with return type. The runtime examples do not establish that every custom domain satisfies the same behavior.",
                "_dmp is a runtime identity marker for the valid univariate representation. The scalar passed directly to DMP.new is an intentionally invalid control, not a result observed from the original discriminant branch.",
                "A generated sympy._version module is injected in memory because the primer fixture checkout lacks it.",
            ],
        },
        indent=2,
        ensure_ascii=False,
    )
    + "\n",
    encoding="utf-8",
)
print("Traced polynomial tests and controls:", output)
