import ast
import dis
import inspect
import json
import sys
import warnings
from collections.abc import Hashable, Iterable
from pathlib import Path
from typing import Any, get_overloads, get_type_hints

import numpy as np
import pandas as pd
import pandas.core.generic as generic_module
import pandas.core.reshape.merge as merge_module
import pandas.core.reshape.pivot as pivot_module
import pandas.core.series as series_module
import pandas.core.tools.datetimes as datetime_module
import pandas.core.tools.timedeltas as timedelta_module
from pandas.core.indexes.frozen import FrozenList

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = {
    "merge": (merge_module, r"pandas\core\reshape\merge.py"),
    "pivot": (pivot_module, r"pandas\core\reshape\pivot.py"),
    "series": (series_module, r"pandas\core\series.py"),
    "datetime": (datetime_module, r"pandas\core\tools\datetimes.py"),
}
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
paths = {}
trees = {}
for name, (module, relative) in MODULES.items():
    source_path = Path(inspect.getsourcefile(module))
    source = source_path.read_text(encoding="utf-8")
    assert source == (ROOT / relative).read_text(encoding="utf-8")
    paths[str(source_path)] = name
    trees[name] = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-merge-pivot-series-datetime" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-merge-pivot-series-datetime", records)
else:
    endings = tuple("\\" + relative for _, relative in MODULES.values())
    candidates = [
        record for record in records if record["file"].endswith(endings) and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 26

names_by_file = {str((ROOT / relative)).casefold(): name for name, (_, relative) in MODULES.items()}
by_line = {}
for record in candidates:
    name = names_by_file[record["file"]]
    by_line.setdefault((name, record["start"]["line"]), []).append(record)

checks = {
    ("merge", 1627): ("right_on", "left_on"),
    ("merge", 1884): ("codes",),
    ("merge", 2017): ("left_on",),
    ("merge", 2020): ("right_on",),
    ("merge", 2088): ("left_on",),
    ("merge", 2089): ("right_on",),
    ("pivot", 160): ("data[to_filter]",),
    ("pivot", 230): ("data[data.notna().all(axis=1)]",),
    ("pivot", 553): ("data", "index"),
    ("pivot", 556): ("index_list", "data_columns"),
    ("series", 5908): ("result",),
    ("datetime", 1101): ("convert_listlike(np.array([arg]), format)[0]",),
    ("datetime", 1209): ('coerce(arg[unit_rev["year"]])', 'coerce(arg[unit_rev["month"]])'),
    ("datetime", 1210): ('coerce(arg[unit_rev["month"]])',),
    ("datetime", 1223): ("coerce(arg[value])",),
}
compiled = {
    key: [compile(expression, key[0], "eval") for expression in expressions]
    for key, expressions in checks.items()
}
events = []
seen = set()
context = ""
tool_id = 4
monitoring = sys.monitoring
instruction_maps = {}


def store(name, line, types, how):
    for record in by_line[(name, line)]:
        event_key = (identity(record), context, tuple(types), how)
        if event_key not in seen:
            seen.add(event_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "scenario": context,
                    "observed_types": types,
                    "observation": how,
                }
            )


def register(code, offset):
    if code.co_filename in paths and code not in instruction_maps:
        instruction_maps[code] = {item.offset: item for item in dis.get_instructions(code)}
        monitoring.set_local_events(tool_id, code, monitoring.events.LINE | monitoring.events.PY_RETURN)


def observe(code, line):
    name = paths[code.co_filename]
    key = (name, line)
    if key not in checks:
        return
    frame = sys._getframe(1)
    values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled[key]]
    if name == "merge":
        if line == 1884:
            assert isinstance(values[0], np.ndarray)
        else:
            assert all(isinstance(value, (list, tuple, pd.Index)) for value in values)
            assert all(len(value) >= 1 for value in values)
    elif name == "pivot":
        if line in (160, 230):
            assert isinstance(values[0], pd.DataFrame)
        elif line == 553:
            data, index = values
            assert isinstance(index, str) and isinstance(data[index], pd.Series)
            values = [[data[index]]]
        else:
            assert all(isinstance(value, list) for value in values)
            assert all(isinstance(value, pd.Series) for group in values for value in group)
    elif name == "series":
        assert isinstance(values[0], pd.Series)
    elif line == 1101:
        assert isinstance(values[0], pd.Timestamp)
    elif line in (1209, 1210):
        assert all(isinstance(value, pd.Series) for value in values)
        if line == 1209:
            assert (values[0] * 10000 + values[1] * 100).tolist() == [20230100, 20240200]
            store(name, 1208, [type(value).__name__ for value in values], "operands evaluated at line 1209")
        else:
            assert (values[0] * 100).tolist() == [100, 200]
    elif line == 1223:
        assert isinstance(values[0], pd.Series)
        assert any(
            overload.__annotations__.get("arg") == "Series"
            for overload in get_overloads(timedelta_module.to_timedelta)
        )
    else:
        raise AssertionError(key)
    store(name, line, [type(value).__name__ for value in values], "line reached; values evaluated separately")


def returned(code, offset, value):
    name = paths[code.co_filename]
    line = instruction_maps[code][offset].positions.lineno
    if name == "merge" and code.co_name == "_validate_left_right_on":
        frame = sys._getframe(1)
        if frame.f_back is not None and frame.f_back.f_lineno == 786:
            assert isinstance(value, tuple) and len(value) == 2
            assert all(isinstance(part, (list, tuple)) for part in value)
            assert all(isinstance(item, Hashable) for part in value for item in part)
            store(name, 786, [type(part).__name__ for part in value], "actual validation return")
    elif (name, line) in {("merge", 1891), ("series", 2689), ("series", 2773), ("series", 5913), ("datetime", 256)}:
        if name == "merge":
            assert isinstance(value, tuple) and all(isinstance(part, FrozenList) for part in value)
            types = [type(part).__name__ for part in value]
        elif name == "series" and line in (2689, 2773):
            assert isinstance(value, Hashable)
            hash(value)
            types = [type(value).__name__]
        else:
            assert isinstance(value, pd.Series)
            types = [type(value).__name__]
        store(name, line, types, "actual function return")


assert inspect.isgeneratorfunction(generic_module.NDFrame.items)
assert get_type_hints(pd.Series.items)["return"] == Iterable[tuple[Hashable, Any]]
series_class = next(node for node in trees["series"].body if isinstance(node, ast.ClassDef) and node.name == "Series")
items_node = next(node for node in series_class.body if isinstance(node, ast.FunctionDef) and node.name == "items")
assert items_node.lineno == 1976 and isinstance(pd.Series([1]).items(), zip)
context = "Series.items declared and inferred return contracts"
store("series", 1976, ["Iterable", "Generator", "zip"], "declared and inferred return contracts")

monitoring.use_tool_id(tool_id, "pandas merge, pivot, Series and datetime witnesses")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.LINE, observe)
monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, returned)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "ordinary merge by an explicit key"
        merged = pd.merge(
            pd.DataFrame({"key": [1, 2], "a": [3, 4]}),
            pd.DataFrame({"key": [1, 2], "b": [5, 6]}),
            on="key",
        )
        assert merged["b"].tolist() == [5, 6]
        context = "asof merge by key and group"
        merged = pd.merge_asof(
            pd.DataFrame({"key": [1, 3], "group": ["a", "a"], "a": [2, 4]}),
            pd.DataFrame({"key": [1, 2], "group": ["a", "a"], "b": [3, 5]}),
            on="key",
            by="group",
        )
        assert merged["b"].tolist() == [3, 5]
        context = "join MultiIndexes with different additional levels"
        left = pd.MultiIndex.from_product([["a", "b"], [1, 2]], names=["key", "left"])
        right = pd.MultiIndex.from_product([["a", "b"], ["x", "y"]], names=["key", "right"])
        joined, _, _ = left.join(right, how="outer", return_indexers=True)
        assert joined.nlevels == 3 and len(joined) == 8
        context = "pivot table with margins and an unused column"
        data = pd.DataFrame(
            {"group": ["a", "a", "b"], "column": ["x", "y", "x"], "value": [1, 2, 3], "extra": [4, 5, 6]}
        )
        table = data.pivot_table(index="group", columns="column", values="value", margins=True)
        assert table.loc["All", "All"] == 2
        context = "pivot with unique index, column and value labels"
        pivoted = data.pivot(index="group", columns="column", values="value")
        assert pivoted.loc["a", "x"] == 1
        context = "Series extrema"
        series = pd.Series([3, 1, 2], index=["a", "b", "c"])
        assert series.idxmin() == "b" and series.idxmax() == "a"
        context = "Series dropna with ignore_index"
        dropped = pd.Series([1.0, None, 2.0]).dropna(ignore_index=True)
        assert dropped.tolist() == [1, 2] and dropped.index.tolist() == [0, 1]
        context = "datetime cache with NaT and None"
        dates = pd.Series([pd.NaT] * 60 + [None] * 60, dtype="object")
        assert pd.to_datetime(dates).isna().all()
        context = "scalar datetime conversion"
        assert pd.to_datetime("2024-01-02") == pd.Timestamp("2024-01-02")
        context = "datetime assembly with numeric Series columns"
        assembled = pd.to_datetime(
            pd.DataFrame({"year": [2023, 2024], "month": [1, 2], "day": [3, 4], "hour": [5, 6]})
        )
        assert assembled.tolist() == [pd.Timestamp("2023-01-03 05:00"), pd.Timestamp("2024-02-04 06:00")]
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.LINE, None)
    monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, None)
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
output = FILES / "pandas-merge-pivot-series-datetime-runtime.json"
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
                "Line events confirm selected original statements were reached; relevant expressions and "
                "values were evaluated separately. Return events capture actual values. The datetime "
                "assembly addition was observed at its first operand. The Series.items override is a "
                "static return-contract mismatch, and its implementation returns zip rather than Generator. "
                "These are selected inputs, not all inputs; source comparison normalizes line endings."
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
