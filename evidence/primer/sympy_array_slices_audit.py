import ast
import collections
import hashlib
import json
import pathlib
import subprocess
import sys
import types


here = pathlib.Path(__file__).parent
root = pathlib.Path(r"Q:\src\primer-cmp\base\projects\sympy")
records = json.loads((here / "verification.json").read_text(encoding="utf-8-sig"))
targets = [r for r in records if 3382 <= r["id"] <= 3393]
assert len(targets) == 12
files = [
    "sympy/tensor/array/tests/test_immutable_ndim_array.py",
    "sympy/tensor/array/tests/test_mutable_ndim_array.py",
]
for i, r in enumerate(targets):
    line = (345, 346, 347, 354, 355, 356, 340, 341, 342, 349, 350, 351)[i]
    assert (r["id"], r["proj"], r["file"], r["line"], r["kind"], r["attr"], r["old"]) == (
        3382 + i, "sympy", files[i // 6], line, "added", "b57fefae2", None,
    )
    assert r["new"].splitlines()[0] == 'Cannot access attribute "tomatrix" for class "Indexed"'

replay_counts = {}
preexisting = {}
for sha, count in (("a28cce407", 0), ("bd343ad2a", 0), ("b57fefae2", 1), ("2981f9f1c", 1)):
    report = json.loads((pathlib.Path(r"Q:\src\primer-cmp\full") / sha / "sympy.json").read_text(encoding="utf-8-sig"))
    assert report["summary"]["filesAnalyzed"] == 1568
    diagnostic_index = collections.Counter()
    for d in report["generalDiagnostics"]:
        filename = d["file"].replace("\\", "/").casefold()
        start = d["range"]["start"]
        diagnostic_index[(filename, start["line"] + 1, start["character"] + 1, d.get("rule"), d["message"])] += 1
    counts = []
    for r in targets:
        counts.append(sum(
            n for (filename, line, col, rule, message), n in diagnostic_index.items()
            if filename.endswith("/" + r["file"].casefold()) and (line, col) == (r["line"], r["col"])
            and rule == "reportAttributeAccessIssue" and message == r["new"]
        ))
    assert counts == [count] * 12, (sha, counts)
    replay_counts[sha] = counts
    if sha in ("bd343ad2a", "b57fefae2"):
        before = {}
        for r in targets:
            found = [
                message.splitlines()[0] for (filename, line, col, rule, message), n in diagnostic_index.items()
                if filename.endswith("/" + r["file"].casefold()) and (line, col) == (r["line"], r["col"])
                and rule == "reportAttributeAccessIssue" and n
            ]
            assert 'Cannot access attribute "tomatrix" for class "Tuple"' in found, (sha, r["id"], found)
            before[r["id"]] = found
        preexisting[sha] = before

probe_results = {}
for sha, count in (("a28cce407", 0), ("bd343ad2a", 0), ("b57fefae2", 1), ("2981f9f1c", 1)):
    payload = json.loads((here / f"sympy-array-repro-{sha}.json").read_text(encoding="utf-8"))
    assert payload["result"]["summary"]["filesAnalyzed"] == 1
    diagnostics = payload["result"]["generalDiagnostics"]
    lines = {}
    for line in (7, 11):
        hits = [d for d in diagnostics if d["range"]["start"]["line"] == line - 1
                and d.get("rule") == "reportAttributeAccessIssue"]
        names = [d["message"].splitlines()[0] for d in hits]
        assert names.count('Cannot access attribute "tomatrix" for class "Indexed"') == count, (sha, line, names)
        assert 'Cannot access attribute "tomatrix" for class "Tuple"' in names
        assert 'Cannot access attribute "tomatrix" for class "Basic"' in names
        lines[line] = names
    reveals = [d["message"] for d in diagnostics if d["severity"] == "information"]
    assert len(reveals) == 2 and all(("Indexed" in msg) == (count == 1) for msg in reveals)
    probe_results[sha] = {"messages": lines, "reveals": reveals}

sys.dont_write_bytecode = True
sys.path.insert(0, str(root))
version = types.ModuleType("sympy._version")
version.__version__ = "0+local"
version.__commit_id__ = None
sys.modules["sympy._version"] = version

import pytest
from sympy import Indexed, Symbol
from sympy.tensor.array.dense_ndim_array import ImmutableDenseNDimArray
from sympy.tensor.array.ndim_array import NDimArray

pytest_args = ["-q", "-p", "no:cacheprovider"] + [str(root / f) + "::test_slices" for f in files]
pytest_exit = int(pytest.main(pytest_args))
assert pytest_exit == 0

observed = collections.defaultdict(list)


def witness(value, record_id):
    observed[record_id].append({
        "type": type(value).__name__, "is_ndim_array": isinstance(value, NDimArray),
        "is_indexed": isinstance(value, Indexed), "has_tomatrix": callable(getattr(value, "tomatrix", None)),
        "shape": [int(dimension) for dimension in value.shape],
    })
    return value


entries = []
for relative in files:
    path = root / relative
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    file_records = [r for r in targets if r["file"] == relative]
    mapped = {}
    for r in file_records:
        matches = [
            node for node in ast.walk(tree) if isinstance(node, ast.Attribute) and node.attr == "tomatrix"
            and node.lineno == r["line"] and node.end_col_offset - len(node.attr) == r["col"] - 1
            and isinstance(node.value, ast.Subscript)
        ]
        assert len(matches) == 1, (r["id"], len(matches))
        node = matches[0]
        assert any(isinstance(func, ast.FunctionDef) and func.name == "test_slices"
                   and func.lineno <= node.lineno <= func.end_lineno for func in tree.body)
        mapped[id(node)] = r["id"]
        entries.append({"id": r["id"], "file": relative, "line": r["line"], "col": r["col"],
                        "operand": ast.get_source_segment(source, node.value)})

    class Instrument(ast.NodeTransformer):
        def visit_Attribute(self, node):
            node = self.generic_visit(node)
            if id(node) in mapped:
                node.value = ast.copy_location(
                    ast.Call(func=ast.Name(id="_witness", ctx=ast.Load()),
                             args=[node.value, ast.Constant(value=mapped[id(node)])], keywords=[]),
                    node.value,
                )
            return node

    module = types.ModuleType("_array_slices_" + path.stem)
    module.__file__ = str(path)
    module.__dict__["_witness"] = witness
    exec(compile(ast.fix_missing_locations(Instrument().visit(tree)), str(path), "exec"), module.__dict__)
    module.test_slices()

assert set(observed) == {r["id"] for r in targets}
for entry in entries:
    results = observed[entry["id"]]
    assert len(results) == 1
    assert all(value["is_ndim_array"] and not value["is_indexed"] and value["has_tomatrix"] for value in results)
    entry["observations"] = results

array = ImmutableDenseNDimArray(range(24), (2, 3, 4))
symbolic = array[Symbol("i", integer=True), 0, 0]
assert isinstance(symbolic, Indexed) and not hasattr(symbolic, "tomatrix")
try:
    symbolic.tomatrix()
except AttributeError as exc:
    invalid_control = {"type": type(symbolic).__name__, "exception": type(exc).__name__}
else:
    raise AssertionError("Expected symbolic indexing result not to have tomatrix")

output = {
    "project_revision": subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"],
                                       check=True, text=True, capture_output=True).stdout.strip(),
    "python_version": sys.version, "pytest_exit": pytest_exit, "pytest_args": pytest_args,
    "source_sha256": {f: hashlib.sha256((root / f).read_bytes()).hexdigest() for f in files},
    "full_project_replay_counts": replay_counts, "other_messages_at_full_project_spans": preexisting,
    "probe_results": probe_results, "records": entries, "symbolic_control": invalid_control,
    "limitations": "The original two tests were run with a synthetic sympy._version module, "
                   "then their AST-instrumented bodies were executed directly. The literal-index "
                   "witnesses are not evidence that symbolic indexing always returns an array.",
}
(here / "sympy-array-slices-audit.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
print("Two original tests passed; all 12 exact operands were arrays with tomatrix.")
