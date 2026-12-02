import importlib
import inspect
import json
import operator
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.arrays import NumpyExtensionArray
from pandas.core.array_algos import replace
from pandas.core.arrays import numpy_ as numpy_array
from pandas.core.arrays import string_ as string_array
from pandas.core.groupby import indexing
from pandas.tests.arrays.string_ import test_string
from pandas.tests.copy_view import test_replace as cow_test_replace
from pandas.tests.frame.methods import test_replace as frame_test_replace
from pandas.util import version
from pandas.util._decorators import doc

from pandas_version_contract_probe import build, build_same_kind
from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
sources = {
    r"pandas\core\array_algos\replace.py": replace,
    r"pandas\core\arrays\numpy_.py": numpy_array,
    r"pandas\core\arrays\string_.py": string_array,
    r"pandas\core\groupby\indexing.py": indexing,
    r"pandas\util\version\__init__.py": version,
    r"pandas\tests\arrays\string_\test_string.py": test_string,
    r"pandas\tests\copy_view\test_replace.py": cow_test_replace,
    r"pandas\tests\frame\methods\test_replace.py": frame_test_replace,
}
for relative, module in sources.items():
    actual = Path(inspect.getsourcefile(module)).read_text(encoding="utf-8")
    assert actual == (ROOT / relative).read_text(encoding="utf-8"), relative
assert pd.__version__ == "2.2.3"
for sha in ("a28cce407", "2981f9f1c"):
    static = json.loads((FILES / f"pandas-version-contract-static-{sha}.json").read_text(encoding="utf-8"))
    assert not static["generalDiagnostics"]

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-contracts" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-contracts", records)
else:
    candidates = [
        record
        for record in records
        if record["verdict"] == "unreviewed"
        and (
            record["file"].endswith(r"\util\version\__init__.py")
            or (
                record["file"].endswith(r"\core\arrays\numpy_.py")
                and record["start"]["line"] in (344, 353)
            )
            or (
                record["file"].endswith(r"\core\arrays\string_.py")
                and record["start"]["line"] in (530, 537)
            )
            or record["file"].endswith(r"\core\groupby\indexing.py")
            or (
                record["file"].endswith(r"\core\array_algos\replace.py")
                and record["start"]["line"] == 132
            )
        )
    ]
    assert len(candidates) == 10

scenario = ""
events = []


def trace(frame, event, result):
    file = frame.f_code.co_filename.replace("/", "\\").casefold()
    line = frame.f_lineno
    for record in candidates:
        suffix = record["file"].split(r"\pandas\pandas", 1)[-1]
        if not file.endswith(suffix):
            continue
        detail = None
        if file.endswith(r"\util\version\__init__.py") and event == "line" and line == record["start"]["line"]:
            left = frame.f_locals["self"]
            right = frame.f_locals["other"]
            detail = {
                "left_type": type(left).__name__,
                "right_type": type(right).__name__,
                "left_key": repr(left._key),
                "right_key": repr(right._key),
            }
        elif file.endswith(r"\core\arrays\numpy_.py") and event == "return" and line == record["start"]["line"]:
            if result is not pd.NaT:
                continue
            detail = {"returned": type(result).__name__, "is_pandas_nat": True}
        elif file.endswith(r"\core\arrays\string_.py") and event == "return" and line == record["start"]["line"]:
            if result is not pd.NA:
                continue
            detail = {"returned": type(result).__name__, "is_pandas_na": True}
        elif file.endswith(r"\core\array_algos\replace.py") and event == "line" and line in (132, 141):
            value = frame.f_locals["value"]
            detail = {"declaration_line": line, "replacement_type": type(value).__name__}
        elif file.endswith(r"\core\groupby\indexing.py") and event == "line" and line == 248:
            owner = frame.f_globals["GroupByIndexingMixin"]
            descriptor = inspect.getattr_static(owner, "_positional_selector")
            assert not callable(descriptor) and not isinstance(descriptor, str)
            detail = {"descriptor": type(descriptor).__name__, "callable": False}
        if detail is not None:
            events.append({"record_identity": identity(record), "scenario": scenario, **detail})
    return trace


def run(name, fn, expected_error=None):
    global scenario
    scenario = name
    sys.settrace(trace)
    try:
        try:
            result = fn()
        except Exception as exc:
            if expected_error is None or not isinstance(exc, expected_error):
                raise
            return {"scenario": name, "exception": type(exc).__name__, "message": str(exc)}
        if expected_error is not None:
            raise AssertionError(f"{name} unexpectedly succeeded")
        return {"scenario": name, "outcome": "passed", "result": repr(result)}
    finally:
        sys.settrace(None)


results = []
for method in ("min", "max"):
    results.append(
        run(
            f"original string {method} test with skipna=False",
            lambda method=method: test_string.test_min_max(method, False, pd.StringDtype("python")),
        )
    )
    array = NumpyExtensionArray(np.array([pd.NaT], dtype=object))
    results.append(
        run(
            f"NumPy extension {method} on an object NaT with skipna=False",
            lambda array=array, method=method: getattr(array, method)(skipna=False),
        )
    )


def replace_string():
    with pd.option_context("mode.copy_on_write", True):
        cow_test_replace.test_replace_regex_inplace(True)


results.append(run("original string regex replacement test", replace_string))
results.append(
    run(
        "original numeric regex replacement test",
        lambda: frame_test_replace.TestDataFrameReplace().test_regex_replace_str_to_numeric(
            frame_test_replace.mix_abc.__wrapped__()
        ),
    )
)

with warnings.catch_warnings():
    warnings.filterwarnings(
        "ignore", message="Creating a LegacyVersion has been deprecated", category=DeprecationWarning
    )
    legacy = version.LegacyVersion("legacy-release")
valid = [(version.Version("1.0"), version.Version("2.0")), (legacy, version.Version("2.0"))]
synthetic = [("mixed", build()), ("modern", build_same_kind())]
for name, op in (("lt", operator.lt), ("le", operator.le), ("ge", operator.ge), ("gt", operator.gt)):
    for index, (left, right) in enumerate(valid):
        results.append(run(f"parsed version comparison {name} case {index}", lambda: op(left, right)))
    for kind, (left, right) in synthetic:
        results.append(
            run(f"synthetic typed {kind} keys comparison {name}", lambda: op(left, right), TypeError)
        )

results.append(run("reload the groupby property decorator", lambda: importlib.reload(indexing).__name__))
descriptor = inspect.getattr_static(indexing.GroupByIndexingMixin, "_positional_selector")
assert not isinstance(descriptor, str) and not callable(descriptor)
assert "docstrings" in inspect.signature(doc).parameters
assert indexing.GroupByPositionalSelector.__doc__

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
    "original_test_invocations": 4,
    "results": results,
    "source_text_matches_checkout_after_newline_normalization": True,
    "matches": matches,
    "unobserved": unobserved,
    "limitation": (
        "The synthetic _BaseVersion instances have declared-type-compatible keys "
        "but violate the invariants of parsed Version and LegacyVersion objects. "
        "The NumPy object arrays were constructed for the probe. Return events "
        "show actual values; source equality normalizes line endings."
    ),
}
(FILES / "pandas-contracts-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
added = [match for match in matches if match["record"]["kind"] == "added"]
removed = [match for match in matches if match["record"]["kind"] == "removed"]
assert len(added) == 9 and len(removed) == 1
(FILES / "pandas-contracts-new-replay-input.json").write_text(
    json.dumps({"matches": added, "removed_matches": removed}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} records across {len(results)} scenarios")
