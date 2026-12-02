import ast
import copy
import dis
import importlib
import inspect
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from pandas import conftest
from pandas.tests.indexes.multi import test_names, test_setops
from pandas.tests.indexing.multiindex import test_partial
from pandas.tests.reshape import test_pivot
from pandas.tests.reshape.concat import test_datetimes
from pandas.tests.series.methods import test_unstack

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (importlib.import_module("pandas.core.indexes.base"), r"pandas\core\indexes\base.py"),
    (importlib.import_module("pandas.core.reshape.merge"), r"pandas\core\reshape\merge.py"),
    (importlib.import_module("pandas.core.reshape.reshape"), r"pandas\core\reshape\reshape.py"),
    (test_names, r"pandas\tests\indexes\multi\test_names.py"),
    (test_setops, r"pandas\tests\indexes\multi\test_setops.py"),
    (test_partial, r"pandas\tests\indexing\multiindex\test_partial.py"),
    (test_datetimes, r"pandas\tests\reshape\concat\test_datetimes.py"),
    (test_pivot, r"pandas\tests\reshape\test_pivot.py"),
    (test_unstack, r"pandas\tests\series\methods\test_unstack.py"),
)
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))
fixture_path = Path(inspect.getsourcefile(conftest))
assert fixture_path.read_text(encoding="utf-8") == (ROOT / r"pandas\conftest.py").read_text(
    encoding="utf-8"
)

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-frozenlist-final" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-frozenlist-final", records)
else:
    candidates = [record for record in records if record["verdict"] == "verified message-only substitution"]
    assert len(candidates) == 15
assert all(record["file"] in sources for record in candidates)

expressions = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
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
    operation = "STORE_ATTR" if isinstance(node.ctx, ast.Store) else "LOAD_ATTR"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(node.value))),
        source_path,
        "eval",
    )
    key = (source_path, node.lineno, node.col_offset, node.end_col_offset, operation, name)
    expressions.setdefault(key, []).append((record, compiled))

events = []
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
    monitoring.set_local_events(tool_id, code, monitoring.events.INSTRUCTION)


def observe(code, offset):
    instruction = instruction_maps[code][offset]
    if instruction.opname not in {"LOAD_ATTR", "STORE_ATTR"}:
        return
    position = instruction.positions
    key = (
        code.co_filename,
        position.lineno,
        position.col_offset,
        position.end_col_offset,
        instruction.opname,
        instruction.argval,
    )
    if key not in expressions:
        return
    frame = sys._getframe(1)
    for record, compiled in expressions[key]:
        receiver = eval(compiled, frame.f_globals, frame.f_locals)
        assert isinstance(receiver, pd.Index) and hasattr(receiver, instruction.argval)
        events.append(
            {
                "record_identity": identity(record),
                "receiver": type(receiver).__name__,
                "operation": instruction.opname,
                "scenario": context,
            }
        )


monitoring.use_tool_id(tool_id, "pandas remaining FrozenList substitutions")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
synthetic_failure = ""
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        context = "original test_setting_names_from_levels_raises; RuntimeError is expected"
        test_names.test_setting_names_from_levels_raises()
        context = "original test_union_duplicates with float index"
        test_setops.test_union_duplicates(pd.Index([1.0, 2.0]), None)
        context = "synthetic unsigned-object test input; later dtype assertion fails"
        unsigned_objects = pd.Index(np.array([np.uint64(1), np.uint64(2)], dtype=object), dtype=object)
        with pytest.raises(AssertionError, match='Attribute "dtype" are different') as failure:
            test_setops.test_union_duplicates(unsigned_objects, None)
        synthetic_failure = str(failure.value)
        assert "[left]:  uint64" in synthetic_failure and "[right]: int64" in synthetic_failure
        for dtype in (int, float):
            context = f"original test_getitem_intkey_leading_level with {dtype.__name__}"
            frame = conftest.multiindex_year_month_day_dataframe_random_data.__wrapped__()
            test_partial.TestMultiIndexPartial().test_getitem_intkey_leading_level(frame, dtype)
        context = "original test_concat_multiindex_datetime_object_index"
        test_datetimes.TestDatetimeConcat().test_concat_multiindex_datetime_object_index()
        context = "original test_pivot_no_values"
        test_pivot.TestPivotTable().test_pivot_no_values()
        context = "original test_unstack_multi_index_categorical_values"
        test_unstack.test_unstack_multi_index_categorical_values()

        context = "public MultiIndex.reindex at a level"
        multi = pd.MultiIndex.from_product([["a", "b"], [1, 2]])
        reindexed, indexer = multi.reindex(["a", "b"], level=0)
        assert reindexed.equals(multi) and indexer is not None
        context = "public DataFrame.merge against a MultiIndex"
        left = pd.DataFrame({"first": ["a", "b"], "second": [1, 2], "x": [10, 20]})
        right = pd.DataFrame({"y": [3, 4]}, index=pd.MultiIndex.from_tuples([("a", 1), ("b", 2)]))
        merged = left.merge(right, left_on=["first", "second"], right_index=True, how="left")
        assert merged["y"].tolist() == [3, 4]
        context = "public DataFrame.unstack with an unused level and sort=False"
        index = pd.MultiIndex(
            levels=[["a", "b"], ["x", "y", "unused"]], codes=[[0, 1], [0, 1]]
        )
        frame = pd.DataFrame({"v": [1, 2]}, index=index)
        result = frame.unstack(sort=False)
        assert result.loc["a", ("v", "x")] == 1
        context = "public DataFrame.unstack with an unused level and sort=True"
        result = frame.unstack(sort=True)
        assert result.loc["a", ("v", "x")] == 1
        context = "public DataFrame.stack with two column levels"
        columns = pd.MultiIndex.from_product([["a", "b"], ["x", "y"]])
        stacked = pd.DataFrame([[1, 2, 3, 4]], columns=columns).stack(future_stack=False)
        assert stacked.loc[(0, "x"), "a"] == 1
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

output = FILES / "pandas-frozenlist-final-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "passing_original_test_invocations": 7,
            "synthetic_test_invocation": {
                "test": "test_union_duplicates",
                "input": "object-dtype Index containing numpy.uint64(1) and numpy.uint64(2)",
                "outcome": "reaches the attribute but later fails the test's dtype assertion",
                "failure": synthetic_failure,
            },
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed, and the "
                "receiver was evaluated separately. The original name-setting test expects "
                "RuntimeError for two assignments even though the receiver has a name attribute. "
                "The additional unsigned-object test input reaches its attribute but the test "
                "later fails a dtype assertion. These witnesses cover selected inputs. "
                "Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} FrozenList differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])
