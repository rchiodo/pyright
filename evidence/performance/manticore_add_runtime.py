import ast
import copy
import hashlib
import importlib
import json
from pathlib import Path
import sys
import types


state = Path(__file__).parent
project = Path(r"Q:\src\primer-cmp\base\projects\manticore")
package = project / "manticore"
source = package / "native" / "cpu" / "arm.py"
for name, path in (
    ("manticore", package),
    ("manticore.core", package / "core"),
    ("manticore.core.smtlib", package / "core" / "smtlib"),
    ("manticore.native", package / "native"),
    ("manticore.native.cpu", package / "native" / "cpu"),
):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module

expression = importlib.import_module("manticore.core.smtlib.expression")
smtlib = sys.modules["manticore.core.smtlib"]
smtlib.issymbolic = expression.issymbolic
smtlib.Operators = importlib.import_module("manticore.core.smtlib.operators")
smtlib.BitVec = expression.BitVec
smtlib.Bool = expression.Bool
bitwise = importlib.import_module("manticore.native.cpu.bitwise")
register = importlib.import_module("manticore.native.cpu.register")

tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
arm_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Armv7Cpu")
names = {"_ADD", "ADC", "UADD8", "UMULL", "set_flags", "commit_flags"}
nodes = [
    copy.deepcopy(node)
    for node in arm_class.body
    if isinstance(node, ast.FunctionDef) and node.name in names
]
nodes += [
    copy.deepcopy(node)
    for node in tree.body
    if isinstance(node, ast.FunctionDef) and node.name == "HighBit"
]
assert {node.name for node in nodes} == names | {"HighBit"}
for node in nodes:
    node.decorator_list = []
namespace = {"__builtins__": __builtins__, **bitwise.__dict__}
exec(compile(ast.fix_missing_locations(ast.Module(nodes, [])), str(source), "exec"), namespace)


class RegisterFile:
    def __init__(self):
        self.registers = {f"APSR_{name}": register.Register(1) for name in "NZCV"}
        self.registers["APSR_GE"] = register.Register(4)

    def read(self, name):
        return self.registers[name].read()

    def write(self, name, value):
        self.registers[name].write(value)


class Cpu:
    address_bit_size = 32
    _ADD = namespace["_ADD"]
    set_flags = namespace["set_flags"]
    commit_flags = namespace["commit_flags"]

    def __init__(self):
        self.regfile = RegisterFile()
        self._last_flags = dict.fromkeys(("N", "Z", "C", "V", "GE"), 0)
        self.instruction = types.SimpleNamespace(mnemonic="adds")


class Operand:
    def __init__(self, value=None):
        self.value = value
        self.written = None

    def read(self):
        return self.value

    def write(self, value):
        self.written = value


def describe(value):
    return {
        "type": type(value).__name__,
        "is_int": isinstance(value, int),
        "is_bitvec": isinstance(value, expression.BitVec),
        "is_bool": isinstance(value, expression.Bool),
        "is_none": value is None,
    }


case = ""
events = []


def trace(frame, event, arg):
    if event != "line" or frame.f_code.co_filename != str(source):
        return trace
    if frame.f_lineno not in (860, 1113, 1117, 1642):
        return trace
    loc = frame.f_locals
    values = {}
    for key in ("uo1", "uo2", "so1", "so2", "c"):
        if key in loc:
            values[key] = describe(loc[key])
    if frame.f_lineno == 1642:
        values["rn"] = describe(loc["rn"].read())
        values["rm"] = describe(loc["rm"].read())
    events.append({"case": case, "line": frame.f_lineno, "values": values})
    return trace


results = {}
sys.settrace(trace)
try:
    case = "original_uadd8_fixture"
    cpu = Cpu()
    dest = Operand()
    namespace["UADD8"](cpu, dest, Operand(0x00FF00FF), Operand(0x00010002))
    assert dest.written == 1 and cpu._last_flags["GE"] == 5
    results[case] = {"destination": dest.written, "GE": cpu._last_flags["GE"]}

    case = "original_add_fixture"
    cpu = Cpu()
    result, carry, overflow = cpu._ADD(44, 55)
    assert result == 99
    results[case] = {"result": result, "carry": carry, "overflow": overflow}

    case = "original_adc_fixture"
    cpu = Cpu()
    cpu.regfile.write("APSR_C", 1)
    dest = Operand()
    namespace["ADC"](cpu, dest, Operand(1), Operand(2))
    assert dest.written == 4
    results[case] = {"result": dest.written}

    case = "original_umull_fixture"
    cpu = Cpu()
    low, high = Operand(), Operand()
    namespace["UMULL"](cpu, low, high, Operand(0xFFFFFFFF), Operand(2))
    assert low.written == 0xFFFFFFFE and high.written == 1
    results[case] = {"low": low.written, "high": high.written}

    case = "symbolic_operands"
    variable = expression.BitVecVariable(size=32, name="operand")
    cpu = Cpu()
    dest = Operand()
    namespace["UADD8"](cpu, dest, Operand(variable), Operand(2))
    assert isinstance(dest.written, expression.BitVec)
    low, high = Operand(), Operand()
    namespace["UMULL"](cpu, low, high, Operand(variable), Operand(2))
    assert isinstance(low.written, expression.BitVec) and isinstance(high.written, expression.BitVec)
    results[case] = {"uadd8": describe(dest.written), "umull_low": describe(low.written)}

    case = "symbolic_add_then_adc"
    cpu = Cpu()
    symbolic_result = cpu._ADD(variable, 2)
    cpu.commit_flags()
    symbolic_carry = cpu.regfile.read("APSR_C")
    assert isinstance(symbolic_carry, expression.Bool)
    dest = Operand()
    try:
        namespace["ADC"](cpu, dest, Operand(1), Operand(2))
    except TypeError as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    else:
        raise AssertionError("ADC with the symbolic carry unexpectedly succeeded")
    results[case] = {
        "first_add_result": describe(symbolic_result[0]),
        "committed_carry": describe(symbolic_carry),
        "UInt_carry": describe(bitwise.UInt(symbolic_carry, 64)),
        "failure": failure,
    }

    case = "bool_in_general_register_control"
    general = register.Register(32)
    general.write(expression.BoolVariable(name="flag"))
    cpu = Cpu()
    low, high = Operand(), Operand()
    try:
        namespace["UMULL"](cpu, low, high, Operand(general.read()), Operand(2))
    except TypeError as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    else:
        raise AssertionError("UMULL with a Boolean general register unexpectedly succeeded")
    results[case] = {"accepted_by_Register": describe(general.read()), "failure": failure}
finally:
    sys.settrace(None)

symbolic_failure = [
    event for event in events if event["case"] == "symbolic_add_then_adc" and event["line"] == 1113
]
assert len(symbolic_failure) == 2
assert symbolic_failure[-1]["values"]["uo1"]["is_int"]
assert symbolic_failure[-1]["values"]["uo2"]["is_int"]
assert symbolic_failure[-1]["values"]["c"]["is_none"]
assert "NoneType" in results["symbolic_add_then_adc"]["failure"]["message"]

try:
    class IntBitVec(int, expression.BitVec):
        pass
except TypeError as error:
    intersection = {"type": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("Unexpectedly created an int/BitVec subclass")
assert "nonempty __slots__" in intersection["message"]

output = {
    "fixture": str(project),
    "source_sha256": {
        str(path.relative_to(project)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (
            source,
            package / "native" / "cpu" / "bitwise.py",
            package / "native" / "cpu" / "register.py",
            package / "core" / "smtlib" / "expression.py",
            package / "core" / "smtlib" / "operators.py",
            project / "tests" / "native" / "test_armv7cpu.py",
        )
    },
    "results": results,
    "events": events,
    "direct_int_bitvec_subclass": intersection,
    "limitations": [
        "Methods were extracted unmodified from the original Armv7Cpu class; decorators and full CPU instruction dispatch were not run.",
        "CPU, operand, and register-file containers are synthetic, but Register, UInt, SInt, operators, and BitVec/Bool expression classes are original.",
        "Concrete fixture inputs and assertions are derived from original ARM tests, but those full tests were not run.",
        "The symbolic ADC sequence commits actual set_flags output through the original commit_flags and real Register implementation; it is a constructed sequence, not an observed original test.",
        "A Bool is accepted by generic Register(32), but ARM's general-purpose-register documentation says general registers use integers; that control is not proof of normal ARM instruction reachability.",
    ],
}
path = state / "manticore-add-runtime.json"
path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("results:", results)
print("trace counts:", {name: sum(event["case"] == name for event in events) for name in results})
print("saved:", path)
