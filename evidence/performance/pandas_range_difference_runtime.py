import ast
import copy
import dis
import inspect
import json
import operator
import sys
from pathlib import Path

import pandas as pd
from pandas.core.indexes import range as range_module
from pandas.tests.indexes.ranges import test_setops

from runtime_record_targets import identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
relative = r"pandas\core\indexes\range.py"
source_path = Path(inspect.getsourcefile(range_module))
source = source_path.read_text(encoding="utf-8")
benchmark = ROOT / relative
assert source == benchmark.read_text(encoding="utf-8")
test_source = Path(inspect.getsourcefile(test_setops))
assert test_source.read_text(encoding="utf-8") == (
    ROOT / r"pandas\tests\indexes\ranges\test_setops.py"
).read_text(encoding="utf-8")
tree = ast.parse(source)
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "RangeIndex")
method = next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == "_difference")

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
candidates = [
    item
    for item in audit["projects"]["pandas"]["records"]
    if item["file"] == str(benchmark).casefold()
    and 800 <= item["start"]["line"] <= 859
]
assert len(candidates) == 28
baseline = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-baseline-1.json").read_text(
        encoding="utf-8-sig"
    )
)["generalDiagnostics"]

expressions = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"] or record["old_rule"]
    text = record["new_message"] or record["old_message"]
    if rule == "reportAttributeAccessIssue":
        name = text.split('attribute "', 1)[1].split('"', 1)[0]
        nodes = [
            node
            for node in ast.walk(method)
            if isinstance(node, ast.Attribute)
            and node.attr == name
            and node.end_lineno == line
            and node.end_col_offset == end
            and node.end_col_offset - len(node.attr) == start
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        expression, op, check = node.value, "LOAD_ATTR", "attribute"
    elif rule == "reportIndexIssue":
        nodes = [
            node
            for node in ast.walk(method)
            if isinstance(node, ast.Subscript)
            and node.value.lineno == line
            and node.value.col_offset == start
            and node.value.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        expression, op, check = node.value, "BINARY_SUBSCR", "subscript"
    elif rule == "reportArgumentType" and "in function \"len\"" in text:
        nodes = [
            node
            for node in ast.walk(method)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "len"
            and len(node.args) == 1
            and node.args[0].lineno == line
            and node.args[0].col_offset == start
            and node.args[0].end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        expression, op, check = node.args[0], "CALL", "len"
    elif rule == "reportOperatorIssue":
        nodes = [
            node
            for node in ast.walk(method)
            if isinstance(node, ast.BinOp)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        expression, op, check = node, "BINARY_OP", "index"
    else:
        assert rule == "reportArgumentType" and "SupportsIndex" in text
        nodes = [
            node
            for node in ast.walk(method)
            if isinstance(node, ast.Subscript)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        expression, op, check = node, "BINARY_SUBSCR", "index"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(body=copy.deepcopy(expression))),
        str(source_path),
        "eval",
    )
    key = (node.lineno, node.end_col_offset, op)
    expressions.setdefault(key, []).append((record, compiled, check))

code = pd.RangeIndex._difference.__code__
assert Path(code.co_filename) == source_path
instructions = {
    instruction.offset: instruction for instruction in dis.get_instructions(code, show_caches=True)
}
events = []
monitoring = sys.monitoring
tool_id = 4


def observe(code, offset):
    instruction = instructions[offset]
    key = (instruction.positions.lineno, instruction.positions.end_col_offset, instruction.opname)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, expression, check in expressions[key]:
        value = eval(expression, frame.f_globals, frame.f_locals)
        if check == "attribute":
            name = (record["new_message"] or record["old_message"]).split('attribute "', 1)[1].split('"', 1)[0]
            assert isinstance(value, pd.Index) and hasattr(value, name)
        elif check == "subscript":
            assert isinstance(value, pd.Index)
        elif check == "len":
            assert isinstance(value, pd.Index) and isinstance(len(value), int)
        else:
            operator.index(value)
        events.append(
            {
                "line": record["start"]["line"],
                "character": record["start"]["character"],
                "rule": record["new_rule"] or record["old_rule"],
                "kind": record["kind"],
                "message": (record["new_message"] or record["old_message"]).splitlines()[0],
                "receiver_or_result": type(value).__name__,
            }
        )


monitoring.use_tool_id(tool_id, "pandas RangeIndex difference exact operations")
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)
try:
    tests = test_setops.TestRangeIndexSetOps()
    tests.test_difference()
    tests.test_difference_sort()
    tests.test_difference_mismatched_step()
    tests.test_difference_interior_overlap_endpoints_preserved()
    tests.test_difference_endpoints_overlap_interior_preserved()
    tests.test_difference_interior_non_preserving()
    test_setops.test_range_difference.hypothesis.inner_test(0, 3, 1, 1, 2, 1)
    test_setops.test_range_difference.hypothesis.inner_test(0, 3, 1, -1, 5, 1)
finally:
    monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    message = record["new_message"] or record["old_message"]
    witnesses = [
        event
        for event in events
        if event["line"] == record["start"]["line"]
        and event["character"] == record["start"]["character"]
        and event["rule"] == (record["new_rule"] or record["old_rule"])
        and event["kind"] == record["kind"]
        and event["message"] == message.splitlines()[0]
    ]
    if witnesses:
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
        matches.append({"record": record, "events": witnesses, "baseline_same_span": same_span})

expected = select_records("pandas-range-difference", audit["projects"]["pandas"]["records"])
assert len(matches) == len(expected) == 28
assert {identity(item["record"]) for item in matches} == {identity(record) for record in expected}

output = FILES / "pandas-range-difference-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_matches_checkout": True,
            "test_invocations": 8,
            "candidate_count": len(candidates),
            "matches": matches,
            "limitation": (
                "Python instruction monitoring confirms each recorded original "
                "operation executed, and the receiver or result expression was "
                "separately evaluated. Witnesses cover only these tests and inputs."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} RangeIndex differences; saved {output}")
