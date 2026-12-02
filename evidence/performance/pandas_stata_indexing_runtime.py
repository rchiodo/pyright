import ast
import dis
import inspect
import io
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pandas.core.indexing as indexing_module
import pandas.core.internals.array_manager as array_module
import pandas.io.stata as stata_module
from pandas.util._decorators import doc

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = {
    "stata": (stata_module, r"pandas\io\stata.py"),
    "indexing": (indexing_module, r"pandas\core\indexing.py"),
    "array": (array_module, r"pandas\core\internals\array_manager.py"),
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
if "pandas-stata-indexing" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-stata-indexing", records)
else:
    endings = tuple("\\" + relative for _, relative in MODULES.values())
    candidates = [
        record for record in records if record["file"].endswith(endings) and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 19

names_by_file = {str((ROOT / relative)).casefold(): name for name, (_, relative) in MODULES.items()}
by_line = {}
for record in candidates:
    name = names_by_file[record["file"]]
    by_line.setdefault((name, record["start"]["line"]), []).append(record)

checks = {
    ("stata", 443): ("year_month._values", 'd["year"]'),
    ("stata", 1966): ("vc.index[vc > 1]",),
    ("stata", 2434): ("data[col]",),
    ("stata", 2588): ("self.data[col]",),
    ("stata", 2589): ("self.data[col]",),
    ("stata", 2930): ("data[col]",),
    ("stata", 3129): ("val",),
    ("stata", 3133): ("val",),
    ("stata", 3575): ("self.data[col]",),
    ("stata", 3581): ("self.data[col]",),
    ("indexing", 2102): ("value[item]",),
    ("array", 832): ("self._axes[1][to_keep]",),
    ("array", 1180): ("new_index",),
    ("array", 1211): ("self._axes[0][to_keep]",),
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
    if name == "stata" and line == 443:
        assert all(isinstance(value, np.ndarray) for value in values)
        assert (values[0] - values[1] * 100).tolist() == [1, 1]
    elif name == "stata" and line == 1966:
        assert isinstance(values[0], pd.Index)
        assert list(values[0]) == ["duplicate"]
    elif name == "stata" and line in (3129, 3133):
        assert isinstance(values[0], str)
    elif name == "array":
        assert isinstance(values[0], pd.Index)
    else:
        assert isinstance(values[0], pd.Series)
    store(name, line, [type(value).__name__ for value in values], "line reached; values evaluated separately")


def returned(code, offset, value):
    name = paths[code.co_filename]
    line = instruction_maps[code][offset].positions.lineno
    if (name, line) == ("stata", 1909):
        assert isinstance(value, pd.DataFrame)
        store(name, line, [type(value).__name__], "actual function return")


assert doc.__annotations__["docstrings"] == "None | str | Callable"
for line, attribute, class_name in (
    (1214, "loc", "_LocIndexer"),
    (1563, "iloc", "_iLocIndexer"),
    (2545, "at", "_AtIndexer"),
    (2589, "iat", "_iAtIndexer"),
):
    value = getattr(indexing_module.IndexingMixin, attribute)
    assert isinstance(value, property) and not callable(value)
    assert getattr(indexing_module, class_name).__doc__ and value.__doc__
    node = next(
        node for node in trees["indexing"].body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    assert node.decorator_list[0].lineno == line
    context = f"doc decorator receives the {attribute} property"
    store("indexing", line, ["property", "str | Callable | None"], "declared parameter and runtime argument")

monitoring.use_tool_id(tool_id, "pandas Stata, indexing and array-manager witnesses")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.LINE, observe)
monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, returned)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "Stata 114 write with dates and categorical values, then select columns"
        data = pd.DataFrame(
            {
                "date": pd.Series([datetime(2023, 1, 1), datetime(2023, 1, 2)], dtype="object"),
                "category": pd.Categorical(["x", "y"]),
                "number": [1, 2],
            }
        )
        buffer = io.BytesIO()
        data.to_stata(buffer, write_index=False, version=114, convert_dates={"date": "tm"})
        buffer.seek(0)
        read = pd.read_stata(buffer, columns=["date", "category"])
        assert read.columns.tolist() == ["date", "category"] and len(read) == 2
        context = "Stata 117 write and read with strL"
        buffer = io.BytesIO()
        pd.DataFrame({"text": ["hello", None], "value": [1, 2]}).to_stata(
            buffer, write_index=False, version=117, convert_strl=["text"]
        )
        buffer.seek(0)
        read = pd.read_stata(buffer)
        assert read["text"].tolist() == ["hello", ""]
        context = "Stata duplicate value labels rejected on read"
        buffer = io.BytesIO()
        pd.DataFrame({"number": [1, 2]}).to_stata(
            buffer, write_index=False, version=114, value_labels={"number": {1: "duplicate", 2: "duplicate"}}
        )
        buffer.seek(0)
        try:
            pd.read_stata(buffer)
        except ValueError as exc:
            assert "not unique" in str(exc)
        else:
            raise AssertionError("Expected duplicate value-label ValueError")
        context = "DataFrame loc assignment with aligned mixed-type columns"
        frame = pd.DataFrame({"a": [0.0, 0.0], "b": ["x", "y"]})
        value = pd.DataFrame({"a": [2.0, 3.0], "b": ["u", "v"]}, index=[1, 0])
        frame.loc[[0, 1], ["a", "b"]] = value
        assert frame["a"].tolist() == [3.0, 2.0] and frame["b"].tolist() == ["v", "u"]
        context = "ArrayManager DataFrame column and Series row deletion and masking"
        with pd.option_context("mode.data_manager", "array"):
            frame = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
            del frame["a"]
            series = pd.Series([1, 2, 3], index=["a", "b", "c"])
            assert series[series > 1].tolist() == [2, 3]
            del series["a"]
            assert frame.columns.tolist() == ["b"] and series.index.tolist() == ["b", "c"]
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
output = FILES / "pandas-stata-indexing-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "public_scenarios": 5,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Line events confirm selected original statements were reached; relevant expressions and "
                "values were evaluated separately. Return events capture actual values. Duplicate value "
                "labels intentionally raise ValueError. The four doc decorator warnings are correct for "
                "the declared argument type even though properties work at runtime. ArrayManager was "
                "explicitly selected using the deprecated mode.data_manager option. These are selected "
                "inputs, not all inputs; source comparison normalizes line endings."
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

replay_input = FILES / "pandas-stata-indexing-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
replay_input.write_text(json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False), encoding="utf-8")
