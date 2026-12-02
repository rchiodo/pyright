import ast
import copy
import dis
import inspect
import io
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pandas.core.indexes import base

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(base))
benchmark = ROOT / r"pandas\core\indexes\base.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
tree = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-index-core" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-index-core", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["verdict"] == "unreviewed"
        and record["start"]["line"] != 7746
    ]
    assert len(candidates) == 17

expressions = {}
returns = {}
for record in candidates:
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"] or record["old_rule"]
    if rule == "reportReturnType":
        nodes = [node for node in ast.walk(tree) if isinstance(node, ast.Return) and node.lineno == line]
        assert len(nodes) == 1, record
        node = nodes[0]
        key = (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset)
        returns.setdefault(key, []).append(record)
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
        operation, check, values = "LOAD_ATTR", "attribute", [node.value]
    elif rule == "reportArgumentType":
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
    else:
        assert rule == "reportOperatorIssue"
        nodes = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Compare)
            and node.lineno == line
            and node.col_offset == start
            and node.end_lineno == line
            and node.end_col_offset == end
        ]
        assert len(nodes) == 1, record
        node = nodes[0]
        operation, name, check, values = "COMPARE_OP", None, "comparison", [node.left, *node.comparators]
    compiled = [
        compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(value))), str(source_path), "eval")
        for value in values
    ]
    key = (node.lineno, node.col_offset, node.end_lineno, node.end_col_offset, operation, name)
    expressions.setdefault(key, []).append((record, check, compiled))

events = []
context = ""
monitoring = sys.monitoring
tool_id = 4
instruction_maps = {}


def register(code, offset):
    if code.co_filename != str(source_path) or code in instruction_maps:
        return
    instruction_maps[code] = {
        instruction.offset: instruction for instruction in dis.get_instructions(code)
    }
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION | monitoring.events.PY_RETURN)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"CALL", "LOAD_ATTR", "COMPARE_OP"}:
        return
    position = instruction.positions
    key = (
        position.lineno,
        position.col_offset,
        position.end_lineno,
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
            assert hasattr(values[0], instruction.argval)
        elif check == "comparison":
            assert len(values) == 2 and isinstance(values[0], (int, float, np.integer, np.floating))
            assert values[0] >= values[1]
        elif record["start"]["line"] == 4909:
            assert isinstance(values[0], list)
            assert values[0] and all(isinstance(value, np.ndarray) for value in values[0])
        elif record["start"]["line"] == 5389:
            assert isinstance(values[0], (int, np.integer))
        else:
            assert isinstance(values[0], pd.Index)
        events.append(
            {
                "record_identity": identity(record),
                "observed_types": [type(value).__name__ for value in values],
                "scenario": context,
            }
        )


def returned(code, offset, result):
    if code not in instruction_maps:
        return
    position = instruction_maps[code][offset].positions
    key = (position.lineno, position.col_offset, position.end_lineno, position.end_col_offset)
    if key not in returns:
        return
    frame = sys._getframe(1)
    for record in returns[key]:
        line = record["start"]["line"]
        if line == 1008:
            assert isinstance(result, type(frame.f_locals["self"]))
        elif line in (4434, 4470):
            assert isinstance(result, tuple) and isinstance(result[0], pd.Index)
        else:
            assert line == 6801 and isinstance(result, np.integer) and not isinstance(result, int)
        events.append(
            {
                "record_identity": identity(record),
                "observed_types": [type(result).__name__]
                + ([type(result[0]).__name__] if isinstance(result, tuple) else []),
                "scenario": context,
            }
        )


class Formattable:
    def __init__(self, value):
        self.value = value

    def format(self):
        return f"formatted-{self.value}"

    def __repr__(self):
        return f"Formattable({self.value})"


monitoring.use_tool_id(tool_id, "pandas Index core exact operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, returned)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    context = "public duplicate-label check; DuplicateLabelError is expected"
    with pytest.raises(pd.errors.DuplicateLabelError):
        pd.DataFrame({"x": [1, 2]}, index=["a", "a"]).set_flags(allows_duplicate_labels=False)
    context = "public Index.ravel"
    assert pd.Index([1, 2]).ravel().equals(pd.Index([1, 2]))
    context = "public DataFrame.info with format-capable index values"
    buffer = io.StringIO()
    pd.DataFrame(
        {"x": [1, 2]}, index=pd.Index([Formattable(1), Formattable(2)], dtype=object)
    ).info(buf=buffer)
    assert "formatted-1" in buffer.getvalue() and "formatted-2" in buffer.getvalue()
    multi = pd.MultiIndex.from_product([["a", "b"], [1, 2]])
    empty_multi = pd.MultiIndex.from_product([[], [1, 2]])
    context = "public MultiIndex intersection with empty input"
    assert len(empty_multi.intersection(multi)) == 0
    context = "public Index intersections with empty left and right inputs"
    empty = pd.Index([], dtype="int64")
    nonempty = pd.Index([1], dtype="int64")
    assert len(empty.intersection(nonempty)) == 0
    assert len(nonempty.intersection(empty)) == 0
    context = "public Index difference of identical and duplicate-containing indexes"
    assert len(pd.Index([1, 2]).difference(pd.Index([1, 2]))) == 0
    assert list(pd.Index([1, 1, 2]).difference(pd.Index([2]))) == [1]
    context = "public MultiIndex.reindex at a level"
    reindexed, indexer = multi.reindex(["a", "b"], level=0)
    assert reindexed.equals(multi) and indexer is not None
    context = "direct internal _reindex_non_unique with an empty target"
    result, indexer, missing = pd.Index([1, 1])._reindex_non_unique(pd.Index([]))
    assert isinstance(result, pd.Index) and len(result) == len(indexer) == 0 and missing is None
    context = "public scalar Index indexing"
    assert pd.Index([1, 2])[0] == 1
    context = "public Series selection with one missing label; KeyError is expected"
    with pytest.raises(KeyError):
        pd.Series([1, 2], index=["a", "b"]).loc[["a", "missing"]]
    context = "public unsigned Index.get_indexer against a signed Index"
    np.testing.assert_array_equal(
        pd.Index([1, 2], dtype="uint64").get_indexer(pd.Index([1, 3], dtype="int64")),
        [0, -1],
    )
    context = "public Index.get_slice_bound for a missing numeric label"
    bound = pd.Index([1, 3]).get_slice_bound(2, "left")
    assert isinstance(bound, np.integer) and not isinstance(bound, int) and bound == 1
    assert hasattr(bound, "__index__") and not hasattr(bound, "to_bytes")
    with pytest.raises(TypeError, match="not JSON serializable"):
        json.dumps(bound)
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

output = FILES / "pandas-index-core-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "slice_bound_contract": {
                "value": int(bound),
                "type": type(bound).__name__,
                "is_python_int": isinstance(bound, int),
                "has_index": hasattr(bound, "__index__"),
                "has_int_to_bytes": hasattr(bound, "to_bytes"),
                "json_serialization_raises_type_error": True,
            },
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed, and the "
                "receiver, argument, or operands were evaluated separately. Return events record "
                "the actual returned value. The empty-target _reindex_non_unique probe directly "
                "calls an internal method; the remaining probes use public operations. "
                "DuplicateLabelError and KeyError are intentionally expected. "
                "These witnesses cover selected inputs. Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} Index core differences; saved {output}")
for record in unobserved:
    print("unobserved", record["start"]["line"], record["new_rule"] or record["old_rule"])

replay_input = FILES / "pandas-index-core-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
assert len(new_matches) == 14
replay_input.write_text(
    json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
