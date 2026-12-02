import ast
import copy
import dis
import inspect
import json
import operator
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.core.reshape import tile
from pandas.tests.reshape import test_cut

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
benchmark = ROOT / r"pandas\core\reshape\tile.py"
source_path = Path(inspect.getsourcefile(tile))
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
test_source = Path(inspect.getsourcefile(test_cut))
assert test_source.read_text(encoding="utf-8") == (
    ROOT / r"pandas\tests\reshape\test_cut.py"
).read_text(encoding="utf-8")
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
tree = ast.parse(source)
lines = source.splitlines()
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-cut" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-cut", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold() and record["verdict"] == "unreviewed"
    ]
assert len(candidates) == 13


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
    if record["new_rule"] == "reportArgumentType":
        nodes = [
            (node, argument)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            for argument in node.args
            if argument.lineno == line
            and argument.col_offset == start
            and argument.end_lineno == line
            and argument.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node, argument = nodes[0]
        compiled = (compile_expression(argument),)
        op, check = "CALL", "argument"
    else:
        assert record["new_rule"] == "reportOperatorIssue"
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.BinOp, ast.AugAssign))
            and node.lineno == line
            and node.end_lineno == line
            and start <= node.col_offset
            and node.end_col_offset <= end
            and all(char in " (" for char in lines[line - 1][start : node.col_offset])
            and all(char in " )" for char in lines[line - 1][node.end_col_offset : end])
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        if isinstance(node, ast.AugAssign):
            assert isinstance(node.target, ast.Name)
            target = ast.Name(id=node.target.id, ctx=ast.Load())
            compiled = (compile_expression(target), compile_expression(node.value))
            check = "subtract" if isinstance(node.op, ast.Sub) else "add"
        else:
            compiled = (compile_expression(node),)
            check = "expression"
        op = "BINARY_OP"
    key = (node.lineno, node.col_offset, node.end_col_offset, op)
    expressions.setdefault(key, []).append((record, check, compiled))

events = []
monitoring = sys.monitoring
tool_id = 4
code = tile._nbins_to_bins.__code__
assert code.co_filename == str(source_path)
instructions = {instruction.offset: instruction for instruction in dis.get_instructions(code)}


def observe(code, offset):
    instruction = instructions[offset]
    if instruction.opname not in {"CALL", "BINARY_OP"}:
        return
    position = instruction.positions
    key = (position.lineno, position.col_offset, position.end_col_offset, instruction.opname)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, check, compiled in expressions[key]:
        values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled]
        if check == "subtract":
            result = operator.sub(*values)
        elif check == "add":
            result = operator.add(*values)
        else:
            result = values[0]
        events.append(
            {
                "record_identity": identity(record),
                "evaluated_values": [type(value).__name__ for value in values],
                "result": type(result).__name__,
            }
        )


monitoring.use_tool_id(tool_id, "pandas cut exact operations")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    test_cut.test_simple()
    test_cut.test_single_bin(9.0, 2)
    test_cut.test_bins(list)
    test_cut.test_no_right()
    values = pd.DatetimeIndex(["2020-01-01", "2020-01-01"])
    result = pd.cut(values, 2)
    assert len(result) == 2 and len(result.categories) == 2
finally:
    monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    assert witnesses, record
    matches.append({"record": record, "events": witnesses})

output = FILES / "pandas-cut-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 4,
            "public_operation_probes": 1,
            "matches": matches,
            "limitation": (
                "Instruction monitoring confirms each recorded original operation executed; "
                "the expression, operands, or argument was separately evaluated. Four original "
                "numeric tests and a public cut operation on equal timestamps cover only selected "
                "inputs, and source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} cut diagnostic changes; saved {output}")
