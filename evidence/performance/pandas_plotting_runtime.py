import ast
import copy
import dis
import inspect
import json
import sys
import warnings
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow as pa
from pandas.plotting._matplotlib import converter
from pandas.tests.plotting import test_converter, test_datetimelike

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_datetimelike, r"pandas\tests\plotting\test_datetimelike.py"),
    (test_converter, r"pandas\tests\plotting\test_converter.py"),
    (converter, r"pandas\plotting\_matplotlib\converter.py"),
)
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
assert matplotlib.__version__ == "3.9.4" and pa.__version__ == "18.1.0"
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-plotting" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-plotting", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 26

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
            assert isinstance(value, (pd.Index, pd.Period))
            assert hasattr(value, instruction.argval)
        else:
            assert isinstance(value, list) and all(isinstance(item, pd.Series) for item in value)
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


monitoring.use_tool_id(tool_id, "pandas plotting test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
xfail_outcome = None
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        tests = test_datetimelike.TestTSPlot()
        context = "original test_finder_daily"
        tests.test_finder_daily()
        context = "original test_frame_inferred"
        tests.test_frame_inferred()
        context = "original test_fake_inferred_business"
        tests.test_fake_inferred_business()
        context = "original test_business_freq"
        tests.test_business_freq()
        context = "original test_business_freq_convert"
        tests.test_business_freq_convert()
        context = "original test_mixed_freq_shared_ax"
        tests.test_mixed_freq_shared_ax()
        context = "original test_mixed_freq_shared_ax_twin_x"
        tests.test_mixed_freq_shared_ax_twin_x()
        context = "original xfail-marked test_mixed_freq_shared_ax_twin_x_irregular_first"
        try:
            tests.test_mixed_freq_shared_ax_twin_x_irregular_first()
            xfail_outcome = "completed without an assertion error"
        except AssertionError as error:
            xfail_outcome = f"assertion failed as permitted by the original xfail mark: {error}"
        context = "original test_quarterly_finder with year_span=11.25"
        test_converter.test_quarterly_finder(11.25)
finally:
    plt.close("all")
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

output = FILES / "pandas-plotting-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "matplotlib": matplotlib.__version__,
            "pyarrow": pa.__version__,
            "backend": matplotlib.get_backend(),
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 9,
            "xfail_outcome": xfail_outcome,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Matplotlib and PyArrow were added only to the isolated runtime, not the "
                "original benchmark environment. Instruction events establish selected "
                "operations were reached; receivers and arguments were evaluated separately. "
                "One original test is xfail-marked. These cover selected inputs, and source "
                "comparison normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} differences; saved {output}")
print("xfail outcome:", xfail_outcome)
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-plotting-new-replay-input.json"
replay_input.write_text(
    json.dumps(
        {"matches": [match for match in matches if match["record"]["kind"] == "added"]},
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
