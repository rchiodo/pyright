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
from pandas.tests.frame.indexing import test_insert
from pandas.tests.frame.methods import test_at_time, test_set_index
from pandas.tests.indexes.datetimes import test_iter, test_scalar_compat
from pandas.tests.series.methods import test_truncate

from runtime_record_targets import MANIFEST, identity, select_records


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\pandas")
MODULES = (
    (test_insert, r"pandas\tests\frame\indexing\test_insert.py"),
    (test_at_time, r"pandas\tests\frame\methods\test_at_time.py"),
    (test_set_index, r"pandas\tests\frame\methods\test_set_index.py"),
    (test_iter, r"pandas\tests\indexes\datetimes\test_iter.py"),
    (test_scalar_compat, r"pandas\tests\indexes\datetimes\test_scalar_compat.py"),
    (test_truncate, r"pandas\tests\series\methods\test_truncate.py"),
)
assert pd.__version__ == "2.2.3" and np.__version__ == "2.1.3"
sources = {}
for module, relative in MODULES:
    source_path = Path(inspect.getsourcefile(module))
    benchmark = ROOT / relative
    source = source_path.read_text(encoding="utf-8")
    assert source == benchmark.read_text(encoding="utf-8")
    sources[str(benchmark).casefold()] = (str(source_path), ast.parse(source))

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = audit["projects"]["pandas"]["records"]
if "pandas-dataframe-datetime-tests" in json.loads(MANIFEST.read_text(encoding="utf-8")):
    candidates = select_records("pandas-dataframe-datetime-tests", records)
else:
    candidates = [
        record for record in records if record["file"] in sources and record["verdict"] == "unreviewed"
    ]
    assert len(candidates) == 30

expressions = {}
for record in candidates:
    source_path, tree = sources[record["file"]]
    line = record["start"]["line"]
    start = record["start"]["character"] - 1
    end = record["end"]["character"] - 1
    rule = record["new_rule"] or record["old_rule"]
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
        operation, check, expression = "LOAD_ATTR", "attribute", node.value
    else:
        assert rule == "reportArgumentType", record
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
        operation, name, check = "CALL", None, "argument"
    compiled = compile(
        ast.fix_missing_locations(ast.Expression(copy.deepcopy(expression))),
        source_path,
        "eval",
    )
    key = (source_path, node.lineno, node.col_offset, node.end_col_offset, operation, name)
    expressions.setdefault(key, []).append((record, check, compiled))

events = []
seen = set()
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
    if instruction.opname not in {"CALL", "LOAD_ATTR"}:
        return
    position = instruction.positions
    key = (
        code.co_filename,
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
            assert isinstance(value, pd.Timestamp)
            assert hasattr(value, instruction.argval)
        elif record["file"].endswith(r"\tests\frame\indexing\test_insert.py") and record["start"]["line"] == 119:
            assert isinstance(value, np.int64) and not isinstance(value, int)
        else:
            assert isinstance(value, (pd.Series, pd.Index, pd.Timestamp))
        witness_key = (identity(record), type(value).__name__, context)
        if witness_key not in seen:
            seen.add(witness_key)
            events.append(
                {
                    "record_identity": identity(record),
                    "observed_type": type(value).__name__,
                    "scenario": context,
                }
            )


monitoring.use_tool_id(tool_id, "pandas dataframe and datetime test operations")
monitoring.register_callback(tool_id, monitoring.events.PY_START, register)
monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, observe)
monitoring.set_events(tool_id, monitoring.events.PY_START)
try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        for frame_type in (pd.DataFrame, pd.Series):
            context = f"original at_time test with {frame_type.__name__}"
            test_at_time.TestAtTime().test_at_time(frame_type)
        context = "original set_index_timezone test"
        test_set_index.TestSetIndex().test_set_index_timezone()
        context = "original truncate_datetimeindex_tz test; naive bounds intentionally raise TypeError"
        test_truncate.TestTruncate().test_truncate_datetimeindex_tz()
        context = "original insert test; duplicate column insertions intentionally raise ValueError"
        test_insert.TestDataFrameInsert().test_insert()
        context = "original insert_int64_loc test"
        test_insert.TestDataFrameInsert().test_insert_int64_loc()
        context = "original iteration_preserves_tz2 test"
        test_iter.TestDatetimeIndexIteration().test_iteration_preserves_tz2()
        context = "original iteration_preserves_tz3 test"
        test_iter.TestDatetimeIndexIteration().test_iteration_preserves_tz3()
        context = "original dti_timestamp_fields test with quarter"
        test_scalar_compat.TestDatetimeIndexOps().test_dti_timestamp_fields("quarter")
        context = "original dti_fields test with timezone None"
        test_scalar_compat.TestDatetimeIndexOps().test_dti_fields(None)
finally:
    monitoring.set_events(tool_id, 0)
    for code in instruction_maps:
        monitoring.set_local_events(tool_id, code, 0)
    monitoring.register_callback(tool_id, monitoring.events.PY_START, None)
    monitoring.register_callback(tool_id, monitoring.events.INSTRUCTION, None)
    monitoring.free_tool_id(tool_id)

assert inspect.signature(pd.DataFrame.insert).parameters["loc"].annotation in (int, "int")
assert not isinstance(np.int64(0), int)
assert np.int64(0).__index__() == 0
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

output = FILES / "pandas-dataframe-datetime-tests-runtime.json"
output.write_text(
    json.dumps(
        {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "source_text_matches_checkout_after_newline_normalization": True,
            "original_test_invocations": 10,
            "insert_loc_annotation": "int",
            "numpy_int64_is_python_int": isinstance(np.int64(0), int),
            "numpy_int64_index_value": np.int64(0).__index__(),
            "matches": matches,
            "unobserved": unobserved,
            "limitation": (
                "Instruction monitoring confirms each recorded operation executed; receivers "
                "and arguments were evaluated separately. Duplicate-column insertions and "
                "timezone-naive truncate bounds intentionally raise exceptions. "
                "DataFrame.insert accepts the tested numpy.int64 at runtime, but its loc "
                "annotation is int. Tests cover selected inputs. "
                "Source-text equality normalizes line endings."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Witnessed {len(matches)} of {len(candidates)} dataframe/datetime differences; saved {output}")
for record in unobserved:
    print("unobserved", record["file"], record["start"]["line"], record["new_message"])

replay_input = FILES / "pandas-dataframe-datetime-tests-new-replay-input.json"
new_matches = [match for match in matches if match["record"]["kind"] == "added"]
assert len(new_matches) == 13
replay_input.write_text(
    json.dumps({"matches": new_matches}, indent=2, ensure_ascii=False),
    encoding="utf-8",
)
