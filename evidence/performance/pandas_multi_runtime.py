import ast
import copy
import dis
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.core.indexes import multi
from pandas.core.indexes.frozen import FrozenList
from pandas.tests.indexes.multi import conftest, test_constructors, test_conversion, test_integrity, test_names

from runtime_record_targets import identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (multi, r"pandas\core\indexes\multi.py"),
    (conftest, r"pandas\tests\indexes\multi\conftest.py"),
    (test_constructors, r"pandas\tests\indexes\multi\test_constructors.py"),
    (test_conversion, r"pandas\tests\indexes\multi\test_conversion.py"),
    (test_integrity, r"pandas\tests\indexes\multi\test_integrity.py"),
    (test_names, r"pandas\tests\indexes\multi\test_names.py"),
)
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    source = source_path.read_text(encoding="utf-8")
    benchmark = ROOT / relative
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
candidates = [
    item
    for item in audit["projects"]["pandas"]["records"]
    if item["file"] in sources
    and item["kind"] == "changed"
    and item["old_message"]
    and item["new_message"]
    and (
        (
            item["new_rule"] == "reportAttributeAccessIssue"
            and item["new_message"].startswith("Cannot access attribute")
            and 'class "FrozenList"' in item["new_message"]
            and item["old_message"].replace("FrozenList*", "FrozenList") == item["new_message"]
        )
        or (
            item["file"].endswith(r"\test_integrity.py")
            and item["start"]["line"] in {34, 35}
            and item["new_rule"] == "reportOperatorIssue"
        )
    )
]
assert len(candidates) == 46

expressions = {}
for record in candidates:
    filename, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    if record["new_rule"] == "reportAttributeAccessIssue":
        name = record["new_message"].split('attribute "', 1)[1].split('"', 1)[0]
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
        op = "LOAD_ATTR"
        operand = nodes[0].value
    else:
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare)
            and node.lineno == line
            and node.col_offset == start + 1
            and node.end_col_offset == end - 1
        ]
        assert len(nodes) == 1, record
        name = ">="
        op = "COMPARE_OP"
        operand = nodes[0].left
        end = nodes[0].end_col_offset
    expression = ast.fix_missing_locations(ast.Expression(body=copy.deepcopy(operand)))
    key = (filename, line, end, op, name)
    assert key not in expressions, key
    expressions[key] = (record, compile(expression, filename, "eval"))

monitoring = sys.monitoring
tool_id = 4
instruction_event = monitoring.events.INSTRUCTION
instructions = {}
events = []


def register_code(code, offset):
    if code.co_filename not in {filename for filename, _ in sources.values()}:
        return
    if code in instructions:
        return
    instructions[code] = {
        instruction.offset: instruction
        for instruction in dis.get_instructions(code, show_caches=True)
    }
    monitoring.set_local_events(tool_id, code, instruction_event)


def observe_instruction(code, offset):
    instruction = instructions[code][offset]
    if instruction.opname not in {"LOAD_ATTR", "COMPARE_OP"}:
        return
    position = instruction.positions
    key = (
        code.co_filename,
        position.lineno,
        position.end_col_offset,
        instruction.opname,
        instruction.argval,
    )
    if key not in expressions:
        return
    record, expression = expressions[key]
    frame = sys._getframe(1)
    value = eval(expression, frame.f_globals, frame.f_locals)
    assert isinstance(value, (pd.Index, np.ndarray)) and not isinstance(value, FrozenList)
    if instruction.opname == "LOAD_ATTR":
        assert hasattr(value, instruction.argval)
    else:
        assert isinstance(value, np.ndarray)
    events.append(
        {
            "file": record["file"],
            "line": record["start"]["line"],
            "character": record["start"]["character"],
            "rule": record["new_rule"],
            "first_line": record["new_message"].splitlines()[0],
            "receiver": type(value).__name__,
            "test_or_function": code.co_name,
        }
    )


monitoring.use_tool_id(tool_id, "pandas MultiIndex exact accesses")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register_code)
monitoring.register_callback(tool_id, instruction_event, observe_instruction)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    idx = conftest.idx.__wrapped__()
    test_integrity.test_labels_dtypes()
    test_integrity.test_values_boxed()
    test_integrity.test_values_multiindex_datetimeindex()
    test_integrity.test_values_multiindex_periodindex()
    test_constructors.test_constructor_mismatched_codes_levels(idx)
    test_constructors.test_na_levels()
    test_constructors.test_from_arrays(idx)
    test_constructors.test_from_frame_dtype_fidelity()
    test_constructors.test_multiindex_inference_consistency()
    test_conversion.test_to_frame_dtype_fidelity()
    test_names.test_get_names_from_levels()
finally:
    monitoring.set_events(tool_id, 0)
    for code in instructions:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, instruction_event, None)
    monitoring.free_tool_id(tool_id)

matches = []
for record in candidates:
    witnesses = [
        event
        for event in events
        if event["file"] == record["file"]
        and event["line"] == record["start"]["line"]
        and event["character"] == record["start"]["character"]
        and event["rule"] == record["new_rule"]
        and event["first_line"] == record["new_message"].splitlines()[0]
    ]
    if witnesses:
        matches.append({"record": record, "events": witnesses})

expected = select_records("pandas-multi", audit["projects"]["pandas"]["records"])
assert len(matches) == len(expected) == 29
assert {identity(item["record"]) for item in matches} == {identity(record) for record in expected}

output = FILES / "pandas-multi-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "source_matches_checkout": True,
            "test_invocations": 11,
            "candidate_count": len(candidates),
            "matches": matches,
            "limitation": (
                "Python instruction monitoring confirms each recorded original "
                "access or comparison actually executed. Its receiver expression "
                "was separately evaluated. Witnesses cover only these tests and "
                "parameters, not every possible MultiIndex input."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} changed diagnostics; saved {output}")
