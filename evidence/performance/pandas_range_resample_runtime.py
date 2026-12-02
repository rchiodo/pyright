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
import pandas.core.indexes.range as range_module
import pandas.core.resample as resample_module

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (range_module, r"pandas\core\indexes\range.py"),
    (resample_module, r"pandas\core\resample.py"),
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
if "pandas-range-resample" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-range-resample", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] in sources
        and record["verdict"] == "unreviewed"
        and (record["new_rule"] or record["old_rule"]) != "reportIncompatibleMethodOverride"
    ]
    assert len(candidates) == 13

expressions = {}
return_records = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"] or record["old_rule"]
    if rule == "reportReturnType":
        return_records.setdefault((source_path, line), []).append(record)
        continue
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
    elif rule == "reportAssignmentType":
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Subscript)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        operation, name, check, operands = "BINARY_SLICE", None, "indexing", (node,)
    elif rule == "reportOperatorIssue":
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.AugAssign)
            and node.lineno == line
            and node.col_offset == start
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        assert isinstance(node.target, ast.Name)
        target = ast.copy_location(ast.Name(id=node.target.id, ctx=ast.Load()), node.target)
        operation, name, check, operands = "BINARY_OP", None, "operator", (target, node.value)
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
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION | monitoring.events.PY_RETURN)


def store(record, types):
    witness_key = (identity(record), tuple(types), context)
    if witness_key not in seen:
        seen.add(witness_key)
        events.append({"record_identity": identity(record), "observed_types": types, "scenario": context})


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR", "BINARY_OP", "BINARY_SLICE"}:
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
            assert isinstance(values[0], pd.DatetimeIndex) and hasattr(values[0], instruction.argval)
        elif check == "argument":
            assert isinstance(values[0], pd.Timestamp)
        elif check == "indexing":
            assert isinstance(values[0], pd.DatetimeIndex)
        else:
            assert isinstance(values[0], pd.Timedelta) and isinstance(values[1], pd.offsets.Tick)
        store(record, [type(value).__name__ for value in values])


def returned(code, offset, value):
    line = instruction_maps[code][offset].positions.lineno
    for record in return_records.get((code.co_filename, line), []):
        if line == 551:
            assert isinstance(value, tuple) and isinstance(value[0], np.ndarray) and isinstance(value[1], pd.RangeIndex)
        elif line == 629:
            assert isinstance(value, tuple) and all(isinstance(item, pd.RangeIndex) for item in value)
        else:
            assert isinstance(value, pd.RangeIndex)
        types = [type(item).__name__ for item in value] if isinstance(value, tuple) else [type(value).__name__]
        store(record, types)


monitoring.use_tool_id(tool_id, "pandas range and resample operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, returned)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "descending RangeIndex factorize with sort"
        codes, unique = pd.RangeIndex(5, 0, -1).factorize(sort=True)
        assert list(codes) == [4, 3, 2, 1, 0] and list(unique) == [1, 2, 3, 4, 5]
        context = "descending RangeIndex sort with indexer"
        values, indexer = pd.RangeIndex(5, 0, -1).sort_values(return_indexer=True)
        assert list(values) == [1, 2, 3, 4, 5] and list(indexer) == [4, 3, 2, 1, 0]
        context = "descending RangeIndex sort without indexer"
        assert list(pd.RangeIndex(5, 0, -1).sort_values()) == [1, 2, 3, 4, 5]
        for name, location, expected in (
            ("first", 0, [1, 2]),
            ("last", -1, [0, 1]),
            ("middle", 1, [0, 2]),
        ):
            context = f"three-element RangeIndex delete {name}"
            assert list(pd.RangeIndex(3).delete(location)) == expected
        context = "daily DatetimeIndex resampling with one NaT"
        result = pd.Series(
            [1, 2, 3], index=pd.DatetimeIndex(["2023-01-01", None, "2023-02-01"])
        ).resample("D").sum()
        assert result.sum() == 4
        context = "right-closed month-end resampling with a last-day endpoint"
        result = pd.Series(
            [1, 2], index=pd.DatetimeIndex(["2023-01-01", "2023-01-31 00:00"])
        ).resample("ME", closed="right").sum()
        assert result.sum() == 3
        context = "right-closed daily TimedeltaIndex resampling"
        result = pd.Series(
            [1, 2], index=pd.to_timedelta(["0 days", "1 days"])
        ).resample("D", closed="right").sum()
        assert result.sum() == 3
        context = "grouped daily resampling with kind=period"
        result = pd.DataFrame(
            {"group": ["a", "a"], "value": [1, 2]},
            index=pd.date_range("2023-01-01", periods=2),
        ).groupby("group").resample("D", kind="period").sum()
        assert isinstance(result.index, pd.MultiIndex) and result["value"].sum() == 3
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, None)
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

output = FILES / "pandas-range-resample-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "public_scenarios": 10,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed; receivers, "
                "arguments and operands were evaluated separately, and return events captured "
                "actual values. These are selected public-API inputs, not all inputs. "
                "Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} range/resample differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-range-resample-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
assert len(new_matches) == 2
replay_input.write_text(
    json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
