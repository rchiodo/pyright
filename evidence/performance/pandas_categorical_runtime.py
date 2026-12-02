import dis
import inspect
import json
import sys
from pathlib import Path

import pandas as pd
from pandas.tests.copy_view import test_replace, util


ROOT = Path(r"Q:\perfbench\projects\pandas")
AUDIT = Path(__file__).with_name("performance-diagnostic-differences.json")
OUT = Path(__file__).with_name("pandas-categorical-runtime.json")
test_source = Path(inspect.getsourcefile(test_replace))
util_source = Path(inspect.getsourcefile(util))
for wheel_file, relative in (
    (test_source, r"pandas\tests\copy_view\test_replace.py"),
    (util_source, r"pandas\tests\copy_view\util.py"),
):
    assert wheel_file.read_text(encoding="utf-8") == (ROOT / relative).read_text(encoding="utf-8")

audit = json.loads(AUDIT.read_text(encoding="utf-8"))
records = [
    item
    for item in audit["projects"]["pandas"]["records"]
    if item["kind"] == "added"
    and item["file"] == str(ROOT / r"pandas\tests\copy_view\test_replace.py").casefold()
    and item["new_rule"] == "reportAttributeAccessIssue"
    and 'attribute "codes"' in item["new_message"]
]
assert len(records) == 48

original = inspect.getattr_static(pd.Categorical, "codes")
assert isinstance(original, property) and original.fget is not None
events = []


def traced_codes(value):
    frame = sys._getframe(1)
    if Path(frame.f_code.co_filename) == test_source:
        instructions = dis.get_instructions(frame.f_code, show_caches=True)
        instruction = next(item for item in instructions if item.offset == frame.f_lasti)
        position = instruction.positions
        events.append(
            {
                "line": frame.f_lineno,
                "column": position.col_offset,
                "end_column": position.end_col_offset,
                "receiver": type(value).__name__,
            }
        )
    return original.fget(value)


pd.Categorical.codes = property(traced_codes, original.fset, original.fdel, original.__doc__)
try:
    for mode in (False, True):
        with pd.option_context("mode.copy_on_write", mode):
            test_replace.test_replace_list_categorical(mode)
            test_replace.test_replace_list_inplace_refs_categorical(mode)
            for value in (1, 1.5):
                for to_replace in (1, [1]):
                    test_replace.test_replace_categorical_inplace_reference(mode, value, to_replace)
                test_replace.test_replace_categorical_inplace(mode, value)
                test_replace.test_replace_categorical(mode, value)
finally:
    pd.Categorical.codes = original

matches = []
for record in records:
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    matching = [
        event
        for event in events
        if event["line"] == record["start"]["line"]
        and event["column"] is not None
        and event["end_column"] is not None
        and event["column"] <= start
        and event["end_column"] >= end
        and event["receiver"] == "Categorical"
    ]
    if not matching:
        raise AssertionError(f"No runtime witness for {record['start']}: {record['new_message']}")
    matches.append({"record": record, "events": matching})

OUT.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "test_source_matches_checkout": True,
            "helper_source_matches_checkout": True,
            "test_invocations": 20,
            "matches": matches,
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} diagnostic records with {len(events)} categorical accesses; saved {OUT}")
