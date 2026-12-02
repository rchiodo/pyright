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
import pytest
from pandas.core.indexes import multi
from pandas.tests.indexes.multi import test_partial_indexing

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(multi))
benchmark = ROOT / r"pandas\core\indexes\multi.py"
source = source_path.read_text(encoding="utf-8")
assert source == benchmark.read_text(encoding="utf-8")
test_source = Path(inspect.getsourcefile(test_partial_indexing))
assert test_source.read_text(encoding="utf-8") == (
    ROOT / r"pandas\tests\indexes\multi\test_partial_indexing.py"
).read_text(encoding="utf-8")
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
tree = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-multi-remaining" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-multi-remaining", records)
else:
    candidates = [
        record
        for record in records
        if record["file"] == str(benchmark).casefold()
        and record["verdict"] in {"unreviewed", "verified message-only substitution"}
    ]
    assert len(candidates) == 18

expressions = {}
for record in candidates:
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
        node = nodes[0]
        expression, op, check = node.value, "LOAD_ATTR", "attribute"
    else:
        assert record["new_rule"] == "reportArgumentType"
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
        op, name, check = "CALL", None, "argument"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
        str(source_path),
        "eval",
    )
    key = (node.lineno, node.col_offset, node.end_col_offset, op, name)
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
        value = eval(compiled, frame.f_globals, frame.f_locals)
        if check == "attribute":
            assert isinstance(value, (pd.Index, np.ndarray)) and hasattr(value, instruction.argval)
        else:
            assert isinstance(value, np.ndarray)
        events.append(
            {
                "record_identity": identity(record),
                "receiver_or_argument": type(value).__name__,
                "scenario": context,
            }
        )


monitoring.use_tool_id(tool_id, "pandas MultiIndex remaining exact operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    context = "two original partial timestamp indexing tests"
    frame = test_partial_indexing.df.__wrapped__()
    test_partial_indexing.test_get_loc_partial_timestamp_multiindex(frame)
    test_partial_indexing.test_partial_string_timestamp_multiindex(frame)

    idx = pd.MultiIndex.from_product([range(3), ["x", "y"]])
    context = "public MultiIndex drop"
    assert list(idx.drop("x", level=1)) == [(0, "y"), (1, "y"), (2, "y")]
    context = "direct internal positional-fallback property"
    assert isinstance(idx._should_fallback_to_positional, (bool, np.bool_))
    context = "missing label selection; KeyError is expected"
    with pytest.raises(KeyError):
        pd.Series(range(6), index=idx).loc[["missing"]]
    context = "public get_locs with slices and reversed labels"
    np.testing.assert_array_equal(idx.get_locs((slice(0, 2), slice(None))), np.arange(6))
    np.testing.assert_array_equal(idx.get_locs((slice(0, 2, 2), slice(None))), [0, 1, 4, 5])
    np.testing.assert_array_equal(idx.get_locs(([2, 0], slice(None))), [4, 5, 0, 1])
    context = "public truncate"
    assert list(idx.truncate(before=0, after=1)) == list(idx[:4])
    context = "public equality operations"
    other = pd.MultiIndex.from_product([range(3), ["x", "y"]])
    assert idx.equals(other) and idx.equal_levels(other)
    context = "direct internal recoding method"
    recoded = list(idx._recode_for_new_levels(idx.levels))
    assert len(recoded) == idx.nlevels
    for actual, expected in zip(recoded, idx.codes):
        np.testing.assert_array_equal(actual, expected)

    dates = pd.MultiIndex.from_product([pd.date_range("2020-01-01", periods=3), ["a", "b"]])
    context = "public partial-date level lookup"
    loc, _ = dates.get_loc_level("2020", level=0)
    assert len(dates[loc]) == 6
    context = "public partial-date slice lookup"
    selected = dates.get_locs((slice("2019", "2021"), slice(None)))
    np.testing.assert_array_equal(selected, np.arange(6))
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

matches = []
unobserved = []
for record in candidates:
    witnesses = [event for event in events if event["record_identity"] == identity(record)]
    if not witnesses:
        unobserved.append(record)
        continue
    matches.append({"record": record, "events": witnesses})
assert matches

output = FILES / "pandas-multi-remaining-runtime.json"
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
                "Instruction monitoring confirms each recorded original operation executed; "
                "the receiver or argument was separately evaluated. The two original tests "
                "and the listed public or direct internal probes cover selected inputs. "
                "The missing-label selection deliberately raises KeyError. Source-text "
                "equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} MultiIndex differences; saved {output}")
for record in unobserved:
    print("unobserved", record["start"]["line"], record["new_message"].splitlines()[0])
