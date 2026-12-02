import ast
import copy
import inspect
import json
import re
import sys
from collections.abc import Sized
from pathlib import Path

import pandas as pd
from pandas.core.arrays.datetimes import DatetimeArray
from pandas.core.indexes import datetimelike
from pandas.core.indexes.datetimelike import DatetimeTimedeltaMixin
from pandas.plotting import _core as plot_core
from pandas.tests.indexes.datetimes import test_setops
from pandas.tests.plotting.frame import test_frame

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
sources = {
    r"pandas\core\indexes\datetimelike.py": datetimelike,
    r"pandas\plotting\_core.py": plot_core,
    r"pandas\tests\indexes\datetimes\test_setops.py": test_setops,
    r"pandas\tests\plotting\frame\test_frame.py": test_frame,
}
for relative, module in sources.items():
    actual = Path(inspect.getsourcefile(module)).read_text(encoding="utf-8")
    assert actual == (ROOT / relative).read_text(encoding="utf-8"), relative
assert pd.__version__ == "2.2.3"
assert str(inspect.signature(DatetimeTimedeltaMixin._intersection).return_annotation) == "Index"

data = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = data["projects"]["pandas"]["records"]
if "pandas-datetime-plot-core" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-datetime-plot-core", records)
else:
    candidates = [
        record
        for record in records
        if record["verdict"] == "unreviewed"
        and (
            record["file"].endswith(r"\core\indexes\datetimelike.py")
            or record["file"].endswith(r"\plotting\_core.py")
        )
    ]
    assert len(candidates) == 11

datetime_source = (ROOT / r"pandas\core\indexes\datetimelike.py").read_text(encoding="utf-8")
tree = ast.parse(datetime_source)
datetime_expressions = {}
for record in candidates:
    if not record["file"].endswith(r"\core\indexes\datetimelike.py") or record["start"]["line"] != 537:
        continue
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    nodes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr == "_value"
        and node.end_lineno == 537
        and node.end_col_offset == end
        and node.end_col_offset - len(node.attr) == start
    ]
    assert len(nodes) == 1, record
    datetime_expressions[identity(record)] = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(nodes[0].value))),
        str(ROOT / r"pandas\core\indexes\datetimelike.py"),
        "eval",
    )

scenario = ""
events = []


def trace(frame, event, result):
    file = frame.f_code.co_filename.replace("/", "\\").casefold()
    line = frame.f_lineno
    if event not in {"line", "return"}:
        return trace
    for record in candidates:
        if not file.endswith(record["file"].split(r"\pandas\pandas", 1)[-1]):
            continue
        if line != record["start"]["line"]:
            continue
        detail = None
        if file.endswith(r"\core\indexes\datetimelike.py") and line == 537 and event == "line":
            receiver = eval(datetime_expressions[identity(record)], frame.f_globals, frame.f_locals)
            assert isinstance(receiver, pd.Timestamp) and isinstance(receiver._value, int)
            detail = {"receiver": type(receiver).__name__, "attribute": "_value"}
        elif file.endswith(r"\core\indexes\datetimelike.py") and line == 601 and event == "return":
            if not isinstance(result, DatetimeArray):
                continue
            assert not isinstance(result, pd.Index)
            detail = {"returned": type(result).__name__, "declared_return": "Index"}
        elif file.endswith(r"\plotting\_core.py") and line == 989 and event == "line":
            y = frame.f_locals["y"]
            if not isinstance(y, pd.Index):
                continue
            receiver = frame.f_locals["data"].index
            name = re.search(r'for class "([^"]+)"', record["new_message"])[1]
            actual = type(receiver).__name__
            if name not in {actual, actual + "*"}:
                continue
            try:
                hash(y)
            except TypeError:
                pass
            else:
                raise AssertionError("The Index value must be unhashable")
            detail = {"receiver": actual, "assigned_value": type(y).__name__, "hashable": False}
        elif file.endswith(r"\plotting\_core.py") and line == 1020 and event == "line":
            if scenario != "original plot with a string label":
                continue
            receiver = frame.f_locals["data"]
            value = frame.f_locals["label_name"]
            assert isinstance(receiver, pd.Series) and isinstance(value, str)
            hash(value)
            detail = {"receiver": type(receiver).__name__, "assigned_value": value, "hashable": True}
        elif file.endswith(r"\plotting\_core.py") and line == 1022 and event == "line":
            value = frame.f_locals["y"]
            if scenario == "duplicate integer columns with a list label":
                assert isinstance(value, int) and not isinstance(value, Sized)
            elif scenario == "original plot with list-like y and labels":
                assert isinstance(value, list) and isinstance(value, Sized)
            else:
                continue
            detail = {"y": repr(value), "y_type": type(value).__name__, "sized": isinstance(value, Sized)}
        if detail is not None:
            events.append({"record_identity": identity(record), "scenario": scenario, **detail})
    return trace


def run(name, fn, expected_error=None):
    global scenario
    scenario = name
    sys.settrace(trace)
    try:
        try:
            fn()
        except Exception as exc:
            if expected_error is None or not isinstance(exc, expected_error):
                raise
            return {"scenario": name, "exception": type(exc).__name__, "message": str(exc)}
        if expected_error is not None:
            raise AssertionError(f"{name} unexpectedly succeeded")
        return {"scenario": name, "outcome": "passed"}
    finally:
        sys.settrace(None)


results = [
    run(
        "original datetime set operations preserving frequency",
        lambda: test_setops.TestDatetimeIndexSetOps().test_setops_preserve_freq(None),
    ),
    run(
        "original business-date intersection",
        lambda: test_setops.TestBusinessDatetimeIndex().test_intersection_bug(),
    ),
    run("original pie plot with a string y", lambda: test_frame.TestDataFramePlots().test_pie_df("Y")),
    run(
        "original plot with a string label",
        lambda: test_frame.TestDataFramePlots().test_donot_overwrite_index_name(),
    ),
    run(
        "original plot with list-like y and labels",
        lambda: test_frame.TestDataFramePlots().test_y_listlike(
            "A", ["B", "C"], ["b", "c"], ["red", "blue"]
        ),
    ),
]
for name, index in (
    ("Index", pd.Index(["x", "y"])),
    ("MultiIndex", pd.MultiIndex.from_tuples([("x", 1), ("y", 2)])),
    ("RangeIndex", pd.RangeIndex(2)),
):
    frame = pd.DataFrame({"a": [1, 2], "b": [2, 3]}, index=index)
    results.append(
        run(
            f"pie plot with an unhashable Index y and {name} rows",
            lambda frame=frame: frame.plot.pie(y=pd.Index(["a", "b"]), subplots=True),
            TypeError,
        )
    )
duplicate = pd.DataFrame([[1, 2], [3, 4]], columns=[0, 0])
results.append(
    run(
        "duplicate integer columns with a list label",
        lambda: duplicate.plot(y=0, label=["a", "b"]),
        TypeError,
    )
)
results.append(
    run(
        "single series with a list label",
        lambda: pd.DataFrame({"a": [1, 2]}).plot(y="a", label=["x"]),
        TypeError,
    )
)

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
output = {
    "original_test_invocations": 5,
    "results": results,
    "source_text_matches_checkout_after_newline_normalization": True,
    "matches": matches,
    "unobserved": unobserved,
    "limitation": (
        "The original tests and separate edge-case calls cover selected inputs. "
        "Matplotlib was available only in the isolated optional-dependency runtime. "
        "Line events establish execution; attribute receivers were evaluated separately. "
        "The DatetimeArray return was observed at the internal method return event, "
        "before the public intersection wrapper."
    ),
}
(FILES / "pandas-datetime-plot-core-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
added = [match for match in matches if match["record"]["kind"] == "added"]
assert len(added) == 2
(FILES / "pandas-datetime-plot-core-new-replay-input.json").write_text(
    json.dumps({"matches": added}, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(f"Witnessed {len(matches)} of {len(candidates)} records across {len(results)} scenarios")
