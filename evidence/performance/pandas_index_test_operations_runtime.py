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
from pandas.tests.indexes.datetimes.methods import test_factorize, test_tz_convert
from pandas.tests.indexes.multi import test_integrity
from pandas.tests.indexes.timedeltas import test_arithmetic
from pandas.tests.indexes.timedeltas.methods import test_insert

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_factorize, r"pandas\tests\indexes\datetimes\methods\test_factorize.py"),
    (test_tz_convert, r"pandas\tests\indexes\datetimes\methods\test_tz_convert.py"),
    (test_integrity, r"pandas\tests\indexes\multi\test_integrity.py"),
    (test_insert, r"pandas\tests\indexes\timedeltas\methods\test_insert.py"),
    (test_arithmetic, r"pandas\tests\indexes\timedeltas\test_arithmetic.py"),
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
if "pandas-index-test-operations" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-index-test-operations", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 15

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
        operation, check, expression = "LOAD_ATTR", "attribute", node.value
    else:
        assert rule == "reportArgumentType", record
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
        node, expression = nodes[0]
        operation, name, check = "CALL", None, "argument"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
        source_path,
        "eval",
    )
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
    instruction_maps[code] = {instruction.offset: instruction for instruction in dis.get_instructions(code)}
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR"}:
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
        value = eval(compiled, frame.f_globals, frame.f_locals)
        if check == "attribute":
            assert isinstance(value, (pd.Index, pd.Timestamp))
            assert hasattr(value, instruction.argval)
        else:
            assert isinstance(value, pd.Index)
        witness_key = (identity(record), type(value).__name__, context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "observed_type": type(value).__name__,
                    "scenario": context,
                }
            )


monitoring.use_tool_id(tool_id, "pandas index test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        context = "original test_insert_empty; invalid positions intentionally raise IndexError"
        test_insert.TestTimedeltaIndexInsert().test_insert_empty()
        context = "original test_arithmetic_zero_freq"
        test_arithmetic.TestTimedeltaIndexArithmetic().test_arithmetic_zero_freq()
        context = "original test_values_multiindex_datetimeindex"
        test_integrity.test_values_multiindex_datetimeindex()
        context = "original test_values_multiindex_periodindex"
        test_integrity.test_values_multiindex_periodindex()
        context = "original test_factorize_no_freq_non_nano with timezone None and sort=True"
        test_factorize.TestDatetimeIndexFactorize().test_factorize_no_freq_non_nano(None, True)
        context = "original test_dti_tz_convert_compat_timestamp with prefix=''"
        test_tz_convert.TestTZConvert().test_dti_tz_convert_compat_timestamp("")
        context = "original test_tz_convert_unsorted with US/Eastern"
        test_tz_convert.TestTZConvert().test_tz_convert_unsorted("US/Eastern")
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

baseline = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-baseline-1.json").read_text(encoding="utf-8-sig")
)["generalDiagnostics"]
candidate = json.loads(
    (Path(r"Q:\perfbench\results\loaded-20261124") / "pandas-candidate-1.json").read_text(encoding="utf-8-sig")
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


matches, unobserved = [], []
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

output = FILES / "pandas-index-test-operations-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 7,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction events establish that selected original operations executed; "
                "receivers and arguments were evaluated separately. The empty-index test "
                "intentionally expects IndexError for two positions. These cover selected "
                "inputs, and source comparison normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-index-test-operations-new-replay-input.json"
replay_input.write_text(
    json.dumps(
        {"matches": [match for match in matches if match["record"]["kind"] == "added"]},
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
