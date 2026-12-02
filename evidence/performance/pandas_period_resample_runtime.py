import ast
import copy
import dis
import inspect
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.core import resample
from pandas.tests.resample import test_period_index

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
benchmark = ROOT / r"pandas\core\resample.py"
source_path = Path(inspect.getsourcefile(resample))
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
test_source = Path(inspect.getsourcefile(test_period_index))
assert test_source.read_text(encoding="utf-8") == (
    ROOT / r"pandas\tests\resample\test_period_index.py"
).read_text(encoding="utf-8")
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"

tree = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-period-resample" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-period-resample", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["start"]["line"] in {2479, 2480, 2507, 2518}
    ]
assert len(candidates) == 7


def compile_expression(node):
    return compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(node))),
        str(source_path),
        "eval",
    )


expressions = {}
for record in candidates:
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
        key = (node.lineno, node.col_offset, node.end_col_offset, "LOAD_ATTR", name)
        expressions.setdefault(key, []).append((record, "attribute", compile_expression(node.value)))
    else:
        assert rule in {"reportCallIssue", "reportArgumentType"}
        nodes = [
            (node, arg)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for arg in [*node.args, *(keyword.value for keyword in node.keywords)]
            if arg.lineno == line
            and arg.col_offset == start
            and arg.end_lineno == line
            and arg.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node, argument = nodes[0]
        assert len(node.args) == 1 and len(node.keywords) == 1 and node.keywords[0].arg == "dtype"
        key = (node.lineno, node.col_offset, node.end_col_offset, "CALL", None)
        expressions.setdefault(key, []).append(
            (record, "constructor", tuple(map(compile_expression, (node.args[0], node.keywords[0].value, node))))
        )

events = []
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}


def register(code, offset):
    if code.co_filename != str(source_path) or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR"}:
        return
    position = instruction.positions
    key = (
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
        if check == "attribute":
            value = eval(compiled, frame.f_globals, frame.f_locals)
            expected_type = pd.Period if record["start"]["line"] in {2479, 2480} else pd.PeriodIndex
            assert isinstance(value, expected_type) and hasattr(value, instruction.argval)
            detail = {"receiver": type(value).__name__, "attribute": instruction.argval}
        else:
            data, dtype, result = (
                eval(expression, frame.f_globals, frame.f_locals) for expression in compiled
            )
            assert isinstance(data, np.ndarray)
            assert isinstance(dtype, pd.PeriodDtype)
            assert isinstance(result, pd.arrays.PeriodArray) and len(result) == len(data)
            detail = {
                "data": type(data).__name__,
                "data_dtype": str(data.dtype),
                "dtype": type(dtype).__name__,
                "dtype_value": str(dtype),
                "constructor_result": type(result).__name__,
            }
        events.append({"record_identity": identity(record), **detail})


monitoring.use_tool_id(tool_id, "pandas period resampling exact operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    factory = test_period_index.simple_period_range_series.__wrapped__()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        test_period_index.TestPeriodIndex().test_basic_downsample(factory)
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
matches = []
removed_matches = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    assert witnesses, record
    same_span = [
        diagnostic["message"]
        for diagnostic in baseline
        if diagnostic["file"].casefold() == record["file"]
        and diagnostic["range"]["start"]["line"] + 1 == record["start"]["line"]
        and diagnostic["range"]["start"]["character"] + 1 == record["start"]["character"]
        and diagnostic["range"]["end"]["line"] + 1 == record["end"]["line"]
        and diagnostic["range"]["end"]["character"] + 1 == record["end"]["character"]
        and diagnostic["severity"] == record["severity"]
    ]
    match = {"record": record, "events": witnesses, "baseline_same_span": same_span}
    (removed_matches if record["kind"] == "removed" else matches).append(match)
assert len(matches) == 4 and len(removed_matches) == 3

output = FILES / "pandas-period-resample-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 1,
            "matches": matches,
            "removed_matches": removed_matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original operation executed; "
                "the receiver or constructor call was separately evaluated. The original "
                "test covers selected inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} present and {len(removed_matches)} removed period-resampling differences; saved {output}")
