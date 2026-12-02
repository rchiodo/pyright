import ast
import copy
import dis
import inspect
import json
import operator
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.core import roperator
from pandas.tests.arithmetic import test_datetime64
from pandas.tests.reshape import test_cut
from pandas.tests.scalar.timedelta import test_arithmetic

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_datetime64, r"pandas\tests\arithmetic\test_datetime64.py"),
    (test_cut, r"pandas\tests\reshape\test_cut.py"),
    (test_arithmetic, r"pandas\tests\scalar\timedelta\test_arithmetic.py"),
)
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-arithmetic-binning-tests" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-arithmetic-binning-tests", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 19

expressions = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"] or record["old_rule"]
    if rule == "reportAttributeAccessIssue":
        name = (record["new_message"] or record["old_message"]).split('attribute "', 1)[1].split('"', 1)[0]
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and node.attr == name
            and node.end_lineno == line
            and node.end_col_offset == end
            and node.end_col_offset - len(node.attr) == start
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        operation, check, operands = "LOAD_ATTR", "attribute", (node.value,)
    elif rule == "reportOperatorIssue":
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.BinOp, ast.Compare))
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        if isinstance(node, ast.BinOp):
            operation, operands = "BINARY_OP", (node.left, node.right)
        else:
            assert len(node.comparators) == 1
            operation, operands = "COMPARE_OP", (node.left, node.comparators[0])
        name, check = None, "operator"
    else:
        assert rule == "reportArgumentType", record
        nodes = [
            (node, expression)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for argument in node.args
            for expression in ast.walk(argument)
            if isinstance(expression, ast.expr)
            and expression.lineno == line
            and expression.col_offset == start
            and expression.end_lineno == line
            and expression.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node, argument = nodes[0]
        operation, name, check, operands = "CALL", None, "argument", (argument,)
    compiled = [
        compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(operand))), source_path, "eval")
        for operand in operands
    ]
    key = (source_path, node.lineno, node.col_offset, node.end_col_offset, operation, name)
    expressions.setdefault(key, []).append((record, check, compiled))

events = []
seen = set()
context = ""
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}
source_paths = {path for path, _ in sources.values()}


def register(code, offset):
    if code.co_filename not in source_paths or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR", "BINARY_OP", "COMPARE_OP"}:
        return
    position = instruction.positions
    key = (
        code.co_filename,
        position.lineno,
        position.col_offset,
        position.end_col_offset,
        instruction.opname,
        instruction.argval if instruction.opname == "LOAD_ATTR" else None,
    )
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, check, compiled in expressions[key]:
        values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled]
        if check == "attribute":
            assert isinstance(values[0], pd.Categorical)
            assert hasattr(values[0], instruction.argval)
        elif record["file"].endswith(r"\tests\scalar\timedelta\test_arithmetic.py"):
            assert any(isinstance(value, (pd.Timedelta, np.number)) for value in values)
        elif check == "argument":
            assert isinstance(values[0], (pd.Timestamp, pd.Index, pd.Series, np.ndarray))
        else:
            assert any(isinstance(value, pd.Series) for value in values)
        types = [type(value).__name__ for value in values]
        witness_key = (identity(record), tuple(types), context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {"record_identity": identity(record), "observed_types": types, "scenario": context}
            )


monitoring.use_tool_id(tool_id, "pandas arithmetic and binning test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "original td_floordiv_numeric_scalar test; each forward operation succeeds"
        test_arithmetic.TestTimedeltaMultiplicationDivision().test_td_floordiv_numeric_scalar()
        context = "original td_rfloordiv_numeric_scalar test; reverse operations intentionally raise TypeError"
        test_arithmetic.TestTimedeltaMultiplicationDivision().test_td_rfloordiv_numeric_scalar()
        context = "original bins_from_interval_index test"
        test_cut.test_bins_from_interval_index()
        context = "original datetime_nan_mask test"
        test_cut.test_datetime_nan_mask()
        context = "original datetime index comparators test with operator.eq"
        test_datetime64.TestDatetimeIndexComparisons().test_comparators(operator.eq)
        context = "original datetime comparison with NaT test with dtype=None and Series"
        test_datetime64.TestDatetimeIndexComparisons().test_dti_cmp_nat(None, pd.Series)
        context = "original datetime object-array subtraction test with Series and no timezone"
        test_datetime64.TestDatetime64Arithmetic().test_dt64arr_sub_dt64object_array(pd.Series, None)
        context = "original datetime offset-array test with pandas.array and reverse addition"
        test_datetime64.TestDatetime64DateOffsetArithmetic().test_dt64arr_add_sub_offset_array(
            None,
            pd.array,
            roperator.radd,
            np.array([pd.offsets.MonthEnd(), pd.offsets.Day(n=2)]),
        )
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

baseline = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-baseline-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]
candidate = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-candidate-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]


def messages_at_span(diagnostics, record):
    return [
        diagnostic["message"]
        for diagnostic in diagnostics
        if diagnostic["file"].casefold() == record["file"]
        and diagnostic["range"]["start"]["line"] + 1 == record["start"]["line"]
        and diagnostic["range"]["start"]["character"] + 1 == record["start"]["character"]
        and diagnostic["range"]["end"]["line"] + 1 == record["end"]["line"]
        and diagnostic["range"]["end"]["character"] + 1 == record["end"]["character"]
        and diagnostic["severity"] == record["severity"]
    ]


matches = []
unobserved = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    if not witnesses:
        unobserved.append(record)
        continue
    matches.append(
        {
            "record": record,
            "events": witnesses,
            "baseline_same_span": messages_at_span(baseline, record),
            "candidate_same_span": messages_at_span(candidate, record),
        }
    )

output = FILES / "pandas-arithmetic-binning-tests-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 8,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed; receivers, "
                "arguments and operands were evaluated separately. The reverse timedelta "
                "operator tests intentionally expect TypeError, while direct __rfloordiv__ "
                "calls return NotImplemented. Pandas's declared overloads omit NumPy numeric "
                "scalars. Tests cover selected inputs. Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} arithmetic/binning differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])
