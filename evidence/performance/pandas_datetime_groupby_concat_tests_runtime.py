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
from pandas.core.arrays.datetimes import DatetimeArray
from pandas.tests.arrays import test_datetimes
from pandas.tests.groupby import test_groupby_dropna
from pandas.tests.reshape.concat import test_series
from pandas.tests.reshape.merge import test_join

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_datetimes, r"pandas\tests\arrays\test_datetimes.py"),
    (test_groupby_dropna, r"pandas\tests\groupby\test_groupby_dropna.py"),
    (test_series, r"pandas\tests\reshape\concat\test_series.py"),
    (test_join, r"pandas\tests\reshape\merge\test_join.py"),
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
if "pandas-datetime-groupby-concat-tests" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-datetime-groupby-concat-tests", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 20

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
        operation, check, values = "LOAD_ATTR", "attribute", [node.value]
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
        node, argument = nodes[0]
        operation, name, check, values = "CALL", None, "argument", [argument]
        if record["file"].endswith(r"\tests\arrays\test_datetimes.py"):
            assert isinstance(node.func, ast.Attribute)
            values.append(node.func.value)
    compiled = [
        compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(value))), source_path, "eval")
        for value in values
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
        values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled]
        if check == "attribute":
            assert isinstance(values[0], (pd.Timestamp, pd.DatetimeIndex, DatetimeArray))
            assert hasattr(values[0], "tz_convert")
        elif record["file"].endswith(r"\tests\arrays\test_datetimes.py"):
            assert isinstance(values[0], pd.Timestamp)
            assert isinstance(values[1], (pd.DatetimeIndex, DatetimeArray))
            message = record["new_message"] or record["old_message"]
            if 'type "NumpyValueArrayLike | ExtensionArray"' in message:
                if not isinstance(values[1], DatetimeArray):
                    continue
            elif not isinstance(values[1], pd.DatetimeIndex):
                continue
        elif record["file"].endswith(r"\tests\groupby\test_groupby_dropna.py"):
            assert values[0] == [1, 2, None]
        elif record["file"].endswith(r"\tests\reshape\concat\test_series.py"):
            assert isinstance(values[0], list) and all(isinstance(item, pd.Series) for item in values[0])
        else:
            assert isinstance(values[0], list) and all(isinstance(item, pd.DataFrame) for item in values[0])
        event_key = (identity(record), context, tuple(type(value).__name__ for value in values))
        if event_key not in seen:
            seen.add(event_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "observed_types": [type(value).__name__ for value in values],
                    "scenario": context,
                }
            )


monitoring.use_tool_id(tool_id, "pandas datetime, groupby, concat and join test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for index in (False, True):
            context = f"original test_searchsorted_different_tz index={index}"
            test_datetimes.TestDatetimeArray().test_searchsorted_different_tz(index)
            context = f"original test_searchsorted_tzawareness_compat index={index}; TypeError expected"
            test_datetimes.TestDatetimeArray().test_searchsorted_tzawareness_compat(index)
        context = "original test_categorical_reducers with sum and range index"
        test_groupby_dropna.test_categorical_reducers("sum", True, False, True, "range")
        context = "original test_categorical_transformers with cumcount and unused request=None"
        test_groupby_dropna.test_categorical_transformers(None, "cumcount", True, False, True)
        context = "original test_categorical_head_tail with head"
        test_groupby_dropna.test_categorical_head_tail("head", True, False, True)
        context = "original test_categorical_agg"
        test_groupby_dropna.test_categorical_agg()
        context = "original test_categorical_transform"
        test_groupby_dropna.test_categorical_transform()
        context = "original test_concat_series"
        test_series.TestSeriesConcat().test_concat_series()
        context = "original test_concat_series_axis1"
        test_series.TestSeriesConcat().test_concat_series_axis1()
        context = "original test_join_many; invalid on= argument intentionally raises ValueError"
        test_join.TestJoin().test_join_many()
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
output = FILES / "pandas-datetime-groupby-concat-tests-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 12,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction events establish that selected original operations executed; receivers and "
                "arguments were evaluated separately. The timezone mismatch and invalid join intentionally "
                "raise exceptions. request=None is unused by the selected transformer. Runtime acceptance "
                "does not override declared types; separate static probes check Timestamp and NumPy choice "
                "arguments. These cover selected inputs, and source comparison normalizes line endings."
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

replay_input = FILES / "pandas-datetime-groupby-concat-tests-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
replay_input.write_text(json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False), encoding="utf-8")
