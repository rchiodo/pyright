import dis
import inspect
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pandas.core.groupby.grouper as grouper_module
import pandas.core.reshape.reshape as reshape_module

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = {
    "groupby": (grouper_module, r"pandas\core\groupby\grouper.py"),
    "reshape": (reshape_module, r"pandas\core\reshape\reshape.py"),
}
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
paths = {}
for name, (module, relative) in MODULES.items():
    source_path = Path(inspect.getsourcefile(module))
    assert source_path.read_text(encoding="utf-8") == (ROOT / relative).read_text(encoding="utf-8")
    paths[str(source_path)] = name
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-groupby-reshape" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-groupby-reshape", records)
else:
    endings = tuple("\\" + relative for _, relative in MODULES.values())
    candidates = [
        record for record in records if record["file"].endswith(endings) and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 11

names_by_file = {str((ROOT / relative)).casefold(): name for name, (_, relative) in MODULES.items()}
by_line = {}
for record in candidates:
    name = names_by_file[record["file"]]
    by_line.setdefault((name, record["start"]["line"]), []).append(record)

checks = {
    ("groupby", 758): ("cat.codes[na_idx]",),
    ("groupby", 760): ("cat.codes[:na_idx]",),
    ("groupby", 789): ("ucodes", "ucodes != -1"),
    ("groupby", 812): ("codes[:na_idx]",),
    ("groupby", 813): ("codes",),
    ("reshape", 350): ("value_columns", "self.removed_level_full"),
    ("reshape", 428): ("ccodes",),
    ("reshape", 766): ("level_vals_nan", "level_codes"),
    ("reshape", 787): ("level_vals_nan", "chunk.columns.codes[-1]"),
    ("reshape", 825): ("level_vals",),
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
    if name == "groupby":
        if line == 758:
            assert isinstance(values[0], np.integer) and values[0] < 0
        else:
            assert all(isinstance(value, np.ndarray) for value in values)
            if line == 789:
                assert values[1].dtype == np.bool_
                values[0][values[1]]
            elif line == 813:
                assert isinstance(values[0] + 1, np.ndarray)
    elif line == 350:
        assert all(isinstance(value, pd.Index) for value in values)
    elif line == 428:
        assert isinstance(values[0], list) and all(isinstance(item, np.ndarray) for item in values[0])
    elif line == 766:
        assert isinstance(values[0], pd.Index) and isinstance(values[1], np.ndarray)
        np.take(values[0], values[1])
    elif line == 787:
        assert isinstance(values[0], pd.Index) and isinstance(values[1], np.ndarray)
        assert isinstance(values[0].take(values[1]), pd.Index)
    else:
        assert isinstance(values[0], pd.Index)
    store(name, line, [type(value).__name__ for value in values], "line reached; values evaluated separately")


def returned(code, offset, value):
    name = paths[code.co_filename]
    line = instruction_maps[code][offset].positions.lineno
    if (name, line) == ("reshape", 845):
        assert isinstance(value, pd.DataFrame)
        store(name, line, [type(value).__name__], "actual function return")


monitoring.use_tool_id(tool_id, "pandas groupby and reshape witnesses")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.LINE, observe)
monitoring.register_callback(tool_id, monitoring.events.PY_RETURN, returned)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        context = "categorical groupby with missing key, observed and unsorted"
        data = pd.DataFrame(
            {"group": pd.Categorical(["a", None, "b", "a"], categories=["a", "b"]), "value": [1, 2, 3, 4]}
        )
        grouped = data.groupby("group", observed=True, dropna=False, sort=False)
        assert grouped["value"].sum().sum() == 10
        result_index = grouped.grouper.groupings[0].result_index
        assert len(result_index) == 3 and result_index.isna().sum() == 1
        context = "unstack single level with ordinary columns"
        index = pd.MultiIndex.from_product([["a", "b"], [1, 2]], names=["outer", "inner"])
        frame = pd.DataFrame({"value": [1, 2, 3, 4]}, index=index)
        assert frame.unstack().shape == (2, 2)
        context = "unstack two of three index levels"
        index = pd.MultiIndex.from_product([["a", "b"], [1, 2], ["x", "y"]], names=["a", "b", "c"])
        frame = pd.DataFrame({"value": range(8)}, index=index)
        assert frame.unstack(["b", "c"]).shape == (2, 4)
        context = "stack irregular MultiIndex columns"
        columns = pd.MultiIndex.from_tuples([("A", "x"), ("A", "y"), ("B", "x")])
        frame = pd.DataFrame([[1, 2, 3], [4, 5, 6]], columns=columns)
        stacked = frame.stack(future_stack=False)
        assert isinstance(stacked, pd.DataFrame) and stacked.shape == (4, 2)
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
output = FILES / "pandas-groupby-reshape-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "public_scenarios": 4,
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Line events confirm selected original statements were reached; relevant expressions and "
                "values were evaluated separately. Return events capture actual values. The group-index "
                "property was explicitly accessed and the legacy stack implementation was selected with "
                "future_stack=False. These are selected inputs, not all inputs; source comparison "
                "normalizes line endings."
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
