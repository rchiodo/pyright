import sys

sys.path.pop(0)
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile


here = Path(__file__).resolve().parent
other = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
projects = Path(r"Q:\src\primer-cmp\base\projects")
mode = sys.argv[1]
result = {"python": sys.version, "mode": mode}
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

if mode == "pygithub":
    project = projects / "PyGithub"
    sys.path[:0] = [str(project), str(other / "grpc-audit-deps"), str(other / "pygithub-audit-deps")]
    import pytest
    from github.PaginatedList import PaginatedList

    original = PaginatedList.__reversed__
    observed = []
    items = []

    def spy(self):
        returned = original(self)
        frame = sys._getframe(1)
        while frame and Path(frame.f_code.co_filename).name != "PaginatedList.py":
            frame = frame.f_back
        if frame and frame.f_lineno == 118:
            observed.append({"type": type(returned).__name__, "iterable": hasattr(returned, "__iter__"),
                             "iterator": hasattr(returned, "__next__")})
        return returned

    def trace(frame, event, arg):
        if (event == "line" and frame.f_code.co_filename.casefold() ==
                str(project / r"tests\PaginatedList.py").casefold() and frame.f_lineno == 119):
            item = frame.f_locals.get("i")
            if item is not None:
                items.append({"type": type(item).__name__, "id": item.id})
        return trace

    PaginatedList.__reversed__ = spy
    sys.settrace(trace)
    try:
        code = pytest.main([r"tests\PaginatedList.py::PaginatedList::testReversedIterationSupportsBuiltinReversed",
                            "-q", "--disable-warnings", "-p", "no:cacheprovider"])
    finally:
        sys.settrace(None)
        PaginatedList.__reversed__ = original
    assert code == 0 and observed and items
    assert all(x["iterable"] and not x["iterator"] for x in observed)
    assert all(x == {"type": "Issue", "id": 4286936} for x in items)
    result.update({"pytest_exit": int(code), "reversed_values": observed, "yielded_items": items,
                   "limit": "Recorded HTTP replay, not live GitHub."})
elif mode == "pylint":
    project = projects / "pylint"
    sys.path[:0] = [str(project), str(other / "pylint-audit-deps")]
    import astroid
    from astroid import nodes
    import pylint
    from pylint.checkers import utils
    from pylint.lint import Run

    sources = [project / r"tests\functional\u\used\used_before_assignment_multiple_targets.py",
               project / r"tests\functional\u\used\used_before_assignment_with_items.py"]
    comparisons = []

    def trace(frame, event, arg):
        if (event == "line" and frame.f_code.co_filename.casefold() ==
                str(project / r"pylint\checkers\utils.py").casefold()
                and frame.f_code.co_name == "_defnode_in_targets" and frame.f_lineno == 326):
            a, b = frame.f_locals["ass_node"], frame.f_locals["var_node"]
            comparisons.append((a.lineno, a.col_offset, b.lineno, b.col_offset))
        return trace

    stdout = io.StringIO()
    sys.settrace(trace)
    try:
        with contextlib.redirect_stdout(stdout):
            run = Run(["--persistent=n", "--score=n", "--reports=n", "--output-format=json", "--disable=all",
                       "--enable=used-before-assignment", *map(str, sources)], exit=False)
    finally:
        sys.settrace(None)
    messages = json.loads(stdout.getvalue())
    expected = {(source.name, line) for source in sources
                for line, text in enumerate(source.read_text(encoding="utf-8").splitlines(), 1)
                if "[used-before-assignment]" in text}
    actual = {(Path(message["path"]).name, message["line"]) for message in messages}
    assert actual == expected and comparisons and all(isinstance(v, int) for row in comparisons for v in row)

    tree = astroid.parse("store = {}\nfirst = store[first] = 0\n")
    assignment = tree.body[1]
    target = next(assignment.targets[0].nodes_of_class(nodes.AssignName))
    variable = next(x for x in assignment.targets[1].nodes_of_class(nodes.Name) if x.name == "first")
    failures = {}
    for label, obj, field in (
        ("target_lineno", target, "lineno"),
        ("target_col_offset", target, "col_offset"),
        ("variable_lineno", variable, "lineno"),
        ("variable_col_offset", variable, "col_offset"),
    ):
        previous = getattr(obj, field)
        setattr(obj, field, None)
        try:
            utils.defnode_in_scope(variable, "first", assignment)
        except TypeError as exc:
            failures[label] = f"TypeError: {exc}"
        else:
            raise AssertionError(f"Expected missing {label} to fail")
        finally:
            setattr(obj, field, previous)
    probe_spec = importlib.util.spec_from_file_location("small_pylint_node_probe", here / "small_pylint_node_probe.py")
    assert probe_spec is not None and probe_spec.loader is not None
    probe = importlib.util.module_from_spec(probe_spec)
    probe_spec.loader.exec_module(probe)
    original_lineno = target.lineno
    try:
        probe.accepted_missing_position(variable, assignment, target)
    except TypeError as exc:
        failures["statically_accepted_probe"] = f"TypeError: {exc}"
    else:
        raise AssertionError("Expected accepted probe to fail in the original comparison")
    finally:
        target.lineno = original_lineno
    result.update({"pylint": pylint.__version__, "astroid": astroid.__version__, "status": run.linter.msg_status,
                   "expected_diagnostic_lines": sorted(expected), "actual_diagnostic_lines": sorted(actual),
                   "comparisons": comparisons, "constructed_missing_position_errors": failures,
                   "limit": "None-position controls mutate parsed nodes; they do not prove ordinary parsing yields None."})
elif mode.startswith("pytest"):
    project = projects / "pytest"
    generated = projects / r"_pytest_venv\Lib\site-packages\_pytest\_version.py"
    spec = importlib.util.spec_from_file_location("_pytest._version", generated)
    assert spec is not None and spec.loader is not None
    version = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(version)
    sys.modules["_pytest._version"] = version
    sys.path.insert(0, str(project / "src"))
    import _pytest
    _pytest._version = version
    import _pytest.pytester as module
    import pytest
    assert Path(module.__file__).resolve() == (project / r"src\_pytest\pytester.py").resolve()
    assert Path(pytest.__file__).resolve() == (project / r"src\pytest\__init__.py").resolve()

    if mode == "pytest-test":
        os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        code = pytest.main([r"testing\test_pytester.py::test_popen_stdin_bytes", "-p", "pytester",
                            "-p", "no:cacheprovider", "-o", "addopts=", "-q"])
        assert code == 0
        result.update({"pytest_exit": int(code), "source": module.__file__, "version_module": str(generated)})
    else:
        tester = object.__new__(module.Pytester)
        original = subprocess.Popen
        spawned = []
        traces = []

        def tracking(*args, **kwargs):
            process = original(*args, **kwargs)
            spawned.append(process)
            return process

        def trace(frame, event, arg):
            if (event == "line" and frame.f_code.co_filename.casefold() ==
                    str(project / r"src\_pytest\pytester.py").casefold()
                    and frame.f_code.co_name == "popen" and frame.f_lineno == 1395):
                proc = frame.f_locals["popen"]
                traces.append({"stdin_type": type(proc.stdin).__name__, "text_mode": bool(proc.text_mode)})
            return trace

        subprocess.Popen = tracking
        sys.settrace(trace)
        try:
            command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"]
            process = tester.popen(command, stdin=b"hello")
            out, err = process.communicate(timeout=20)
            assert out == b"hello" and err == b"" and process.returncode == 0
            with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as file:
                process = tester.popen(command, stdout=file, stdin=b"hello")
                out, err = process.communicate(timeout=20)
                file.seek(0)
                assert out is None and err == b"" and file.read() == "hello" and not process.text_mode
            failures = {}
            for label, kwargs in (("text", {"text": True}), ("encoding", {"encoding": "utf-8"}),
                                  ("universal_newlines", {"universal_newlines": True})):
                try:
                    tester.popen(command, stdin=b"hello", **kwargs)
                except TypeError as exc:
                    failures[label] = f"TypeError: {exc}"
                else:
                    raise AssertionError(f"{label} should reject bytes")
            process = subprocess.Popen([sys.executable, "-c", "pass"], stdin=subprocess.PIPE)
            assert process.stdin is not None and not process.text_mode
            try:
                process.stdin.write("input")
            except TypeError as exc:
                result["default_string_write"] = f"TypeError: {exc}"
            else:
                raise AssertionError("Binary stdin should reject str")
        finally:
            sys.settrace(None)
            subprocess.Popen = original
            for process in spawned:
                if process.poll() is None:
                    if process.stdin is not None and not process.stdin.closed:
                        process.stdin.close()
                    process.wait(timeout=20)
                for stream in (process.stdin, process.stdout, process.stderr):
                    if stream is not None and not stream.closed:
                        stream.close()
        assert len(traces) == 5 and not any(x["text_mode"] for x in traces[:2])
        assert all(x["text_mode"] for x in traces[2:])
        result.update({"trace": traces, "text_mode_failures": failures, "default_bytes_output": "hello",
                       "text_stdout_binary_process": True, "source": module.__file__,
                       "generated_version": str(generated)})
else:
    raise ValueError(mode)

path = here / f"small-{mode}-independent-runtime.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Wrote", path)
