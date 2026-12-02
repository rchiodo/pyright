import ast
import inspect
import json
import sys
import warnings
from collections.abc import Hashable, Iterable
from pathlib import Path
from typing import get_type_hints

import numpy as np
import pandas as pd
import pandas.core.frame as frame_module
import pandas.core.generic as generic_module

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
source_path = Path(inspect.getsourcefile(frame_module))
source = source_path.read_text(encoding="utf-8")
assert source == (ROOT / r"pandas\core\frame.py").read_text(encoding="utf-8")
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
tree = ast.parse(source)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-frame" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-frame", records)
else:
    candidates = [
        record
        for record in records
        if record["file"].endswith(r"\pandas\core\frame.py") and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 13

by_line = {}
for record in candidates:
    by_line.setdefault(record["start"]["line"], []).append(record)
assert sorted(by_line) == [1497, 2681, 4001, 4051, 4162, 4436, 4617, 6181, 6436, 6464, 8764, 12214]

checks = {
    2681: ("name", "dtype_mapping"),
    4001: ("self.index[i]",),
    4051: ("new_axis",),
    4162: ("new_columns",),
    4436: ("cols",),
    4617: ("name",),
    6181: ("index[index.duplicated()]",),
    6436: ("zip(self.index.levels, self.index.codes)",),
    6464: ("level_values",),
    8764: ("other_series",),
    12214: ("by[0]",),
}
compiled = {
    line: [compile(expression, str(source_path), "eval") for expression in expressions]
    for line, expressions in checks.items()
}
events = []
seen = set()
context = ""
tool_id = 4
monitoring = sys.monitoring
monitored = set()


def register(code, offset):
    if code.co_filename == str(source_path) and code not in monitored:
        monitored.add(code)
        monitoring.set_local_events(tool_id, code, monitoring.events.LINE)


def observe(code, line):
    if line not in checks:
        return
    frame = sys._getframe(1)
    values = [eval(expression, frame.f_globals, frame.f_locals) for expression in compiled[line]]
    if line == 2681:
        assert isinstance(values[0], Hashable) and isinstance(values[1], dict)
        assert values[0] in values[1]
    elif line in (4001, 4617, 12214):
        assert isinstance(values[0], Hashable)
        hash(values[0])
    elif line in (4051, 4162, 4436, 6181):
        assert isinstance(values[0], pd.Index)
        if line == 6181:
            assert callable(values[0].unique)
    elif line == 6436:
        assert isinstance(values[0], zip)
        pairs = list(values[0])
        assert pairs and all(isinstance(level, pd.Index) and isinstance(labels, np.ndarray) for level, labels in pairs)
    elif line == 6464:
        assert isinstance(values[0], np.ndarray) and values[0].dtype == np.dtype("O")
    elif line == 8764:
        assert isinstance(values[0], pd.Series)
    else:
        raise AssertionError(line)
    for record in by_line[line]:
        event_key = (identity(record), context, tuple(type(value).__name__ for value in values))
        if event_key not in seen:
            seen.add(event_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "scenario": context,
                    "observed_types": [type(value).__name__ for value in values],
                }
            )


assert inspect.isgeneratorfunction(generic_module.NDFrame.items)
assert inspect.isgeneratorfunction(pd.DataFrame.items)
assert get_type_hints(pd.DataFrame.items)["return"] == Iterable[tuple[Hashable, pd.Series]]
frame_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "DataFrame")
items_node = next(node for node in frame_class.body if isinstance(node, ast.FunctionDef) and node.name == "items")
assert items_node.lineno == 1497
events.append(
    {
        "record_identity": identity(by_line[1497][0]),
        "scenario": "declared Iterable override of inferred Generator return",
        "observed_types": ["Iterable", "Generator"],
    }
)

monitoring.use_tool_id(tool_id, "pandas DataFrame diagnostic witnesses")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.LINE, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "to_records with index and column dtype dictionaries"
        df = pd.DataFrame({"value": [1, 2]}, index=pd.Index([10, 11], name="index"))
        records_output = df.to_records(index_dtypes={"index": "int64"}, column_dtypes={"value": "int64"})
        assert records_output.dtype.names == ("index", "value")
        context = "iloc row and ordinary column selection"
        assert df.iloc[0]["value"] == 1 and df["value"].tolist() == [1, 2]
        context = "groupby selected columns"
        grouped = pd.DataFrame({"group": ["a", "a"], "value": [1, 2]})
        assert grouped.groupby("group")[["value"]].sum().loc["a", "value"] == 3
        context = "MultiIndex column prefix selection"
        columns = pd.MultiIndex.from_tuples([("top", "a"), ("top", "b"), ("other", "c")])
        multi = pd.DataFrame([[1, 2, 3]], columns=columns)
        assert multi["top"].columns.tolist() == ["a", "b"]
        context = "MultiIndex column prefix assignment"
        multi["top"] = pd.DataFrame({"a": [4], "b": [5]})
        assert multi["top"].iloc[0].tolist() == [4, 5]
        context = "set_index duplicate integrity rejection"
        try:
            pd.DataFrame({"id": [1, 1], "value": [2, 3]}).set_index("id", verify_integrity=True)
        except ValueError as exc:
            assert "duplicate keys" in str(exc)
        else:
            raise AssertionError("Expected duplicate-index ValueError")
        context = "reset_index with object-valued MultiIndex"
        reset = pd.DataFrame(
            {"value": [3, 4]}, index=pd.MultiIndex.from_tuples([("a", "x"), ("b", "y")], names=["i", "j"])
        ).reset_index()
        assert reset["i"].tolist() == ["a", "b"] and reset["j"].tolist() == ["x", "y"]
        context = "combine ordinary unique columns"
        combined = pd.DataFrame({"a": [1, 2]}).combine(pd.DataFrame({"a": [3, 4]}), np.minimum)
        assert combined["a"].tolist() == [1, 2]
        context = "single-column table quantile"
        quantile = pd.DataFrame({"a": [1, 2, 3]}).quantile([0.5], method="table", interpolation="nearest")
        assert quantile.loc[0.5, "a"] == 2
        context = "DataFrame.items runtime generator"
        iterator = pd.DataFrame({"a": [1]}).items()
        assert inspect.isgenerator(iterator) and list(iterator)[0][0] == "a"
finally:
    monitoring.set_events(tool_id, 0)
    for code in monitored:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.LINE, None)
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
output = FILES / "pandas-frame-runtime.json"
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
                "Line events confirm selected original statements were reached; their relevant values or "
                "expressions were evaluated separately. The duplicate-index error is expected. The items "
                "override is a static return-annotation mismatch even though both implementations yield "
                "generators at runtime. These are selected inputs, not all inputs; source comparison "
                "normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} DataFrame differences; saved {output}")
for record in unobserved:
    print("unobserved", record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-frame-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
replay_input.write_text(json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False), encoding="utf-8")
