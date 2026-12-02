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
from pandas.tests.indexes.datetimes.methods import test_round
from pandas.tests.indexes.timedeltas import test_scalar_compat

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_round, r"pandas\tests\indexes\datetimes\methods\test_round.py"),
    (test_scalar_compat, r"pandas\tests\indexes\timedeltas\test_scalar_compat.py"),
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
if "pandas-scalar-round" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-scalar-round", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 6

expressions = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    assert record["new_rule"] == "reportCallIssue" and record["kind"] == "added"
    nodes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "round"
        and node.lineno == line
        and node.col_offset == start
        and node.end_lineno == line
        and node.end_col_offset == end
    ]
    assert len(nodes) == 1, record
    node = nodes[0]
    assert not node.args and len(node.keywords) == 1 and node.keywords[0].arg == "freq"
    values = (node.func.value, node.keywords[0].value)
    compiled = [
        compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(value))), source_path, "eval")
        for value in values
    ]
    key = (source_path, node.lineno, node.col_offset, node.end_col_offset)
    expressions.setdefault(key, []).append((record, compiled))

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
    if instruction.opname != "CALL":
        return
    position = instruction.positions
    key = (code.co_filename, position.lineno, position.col_offset, position.end_col_offset)
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled in expressions[key]:
        receiver, freq = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled]
        assert isinstance(receiver, (pd.Timestamp, pd.Timedelta))
        assert freq in ("h", "foo", "ME")
        witness_key = (identity(record), type(receiver).__name__, freq, context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "receiver": type(receiver).__name__,
                    "freq": freq,
                    "scenario": context,
                }
            )


monitoring.use_tool_id(tool_id, "pandas scalar round calls")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        context = "original datetime test_round with timezone None and unit='ns'; ValueError expected for foo and ME"
        test_round.TestDatetimeIndexRound().test_round(None, "ns")
        context = "original test_tdi_round; ValueError expected for foo and ME"
        test_scalar_compat.TestVectorizedTimedelta().test_tdi_round()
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


def diagnostics_on_line(diagnostics, record):
    return [
        diagnostic
        for diagnostic in diagnostics
        if diagnostic["file"].casefold() == record["file"]
        and diagnostic["range"]["start"]["line"] + 1 == record["start"]["line"]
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
            "baseline_same_line": diagnostics_on_line(baseline, record),
            "candidate_same_line": diagnostics_on_line(candidate, record),
        }
    )

output = FILES / "pandas-scalar-round-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 2,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction events establish that selected original calls executed; "
                "receivers and frequency arguments were evaluated separately. The two "
                "invalid frequency strings intentionally raise ValueError in the tests. "
                "These cover selected inputs, and source comparison normalizes line endings."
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

replay_input = FILES / "pandas-scalar-round-new-replay-input.json"
replay_input.write_text(json.dumps({"matches": matches}, indent=2, ensure_ascii=False), encoding="utf-8")
