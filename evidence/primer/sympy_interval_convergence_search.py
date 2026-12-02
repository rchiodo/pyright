"""Search bounded original convergence assertions for the indirect interval."""

import ast
import importlib
import json
import os
import subprocess
import sys
import types
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\sympy")
TEST = ROOT / r"sympy\concrete\tests\test_sums_products.py"
TARGET = ROOT / r"sympy\concrete\summations.py"
OUTPUT = FILES / "sympy-interval-convergence-search.json"
LINES = (1131, 1132, 1136, 1137, 1138, 1139, 1142, 1145, 1177, 1213, 1214)
CONSTRUCTED = {
    "nested_convergent": "Sum(1/(n*log(n)*log(log(n))*log(log(log(n)))**2), (n, 100, oo)).is_convergent()",
    "nested_divergent": "Sum(1/(n*log(n)*log(log(n))*log(log(log(n)))), (n, 100, oo)).is_convergent()",
    "oscillatory": "Sum((1 + sin(log(n)))/(n*log(n)**2), (n, 3, oo)).is_convergent()",
    "oscillatory_denominator": "Sum(1/(n*log(n)**2*(2 + sin(log(n)))), (n, 3, oo)).is_convergent()",
}


def worker(case):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    version = types.ModuleType("sympy._version")
    version.__version__ = "0+local"
    version.__commit_id__ = None
    sys.modules["sympy._version"] = version
    module = importlib.import_module("sympy.concrete.tests.test_sums_products")
    from sympy import Interval

    tree = ast.parse(TEST.read_text(encoding="utf-8"), filename=str(TEST))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    line = int(case) if case.isdigit() else None
    if line is not None:
        statement, = [node for function in functions for node in function.body
                      if isinstance(node, ast.Assert) and node.lineno == line]
        source = ast.get_source_segment(TEST.read_text(encoding="utf-8"), statement)
    else:
        source = CONSTRUCTED[case]
        statement = ast.parse("constructed_result = " + source).body[0]
    if line in (1136, 1137):
        setup, = [node for function in functions for node in function.body
                  if isinstance(node, ast.Assign) and node.lineno == 1135]
        exec(compile(ast.fix_missing_locations(ast.Module([setup], [])), str(TEST), "exec"), module.__dict__)
    events = []
    exits = []
    last_lines = {}

    def trace(frame, event, arg):
        if frame.f_code.co_filename.lower() != str(TARGET).lower() or frame.f_code.co_name != "is_convergent":
            return None
        if event == "line":
            last_lines[id(frame)] = frame.f_lineno
            if frame.f_lineno == 627:
                value = frame.f_locals["interval"]
                events.append({"type": type(value).__name__, "is_interval": isinstance(value, Interval),
                               "repr": str(value)})
        if event == "return":
            exits.append({"last_line": last_lines.pop(id(frame), None), "value": str(arg)})
        return trace

    sys.settrace(trace)
    try:
        try:
            exec(compile(ast.fix_missing_locations(ast.Module([statement], [])), str(TEST), "exec"), module.__dict__)
        except NotImplementedError as error:
            status = f"NotImplementedError: {error}"
        else:
            status = "passed"
    finally:
        sys.settrace(None)
    print(json.dumps({"case": case, "source": source, "status": status, "events": events, "exits": exits}))


def main():
    if len(sys.argv) == 2:
        worker(sys.argv[1])
        return
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    results = {}
    for line in (*map(str, LINES), *CONSTRUCTED):
        command = [
            sys.executable, "-c",
            "import sys; p=sys.argv[1]; sys.argv=[p,sys.argv[2]]; "
            "__file__=p; exec(compile(open(p,encoding='utf-8').read(),p,'exec'))",
            str(Path(__file__)), str(line),
        ]
        try:
            run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=30)
        except subprocess.TimeoutExpired as error:
            results[str(line)] = {
                "status": "timeout", "timeout_seconds": 30,
                "stdout": (error.stdout or b"").decode("utf-8", errors="replace"),
                "stderr": (error.stderr or b"").decode("utf-8", errors="replace"), "command": command,
            }
        else:
            assert run.returncode == 0, (line, run.returncode, run.stdout, run.stderr)
            results[str(line)] = {"status": "completed", "output": json.loads(run.stdout), "command": command}
        print(line, results[str(line)]["status"], flush=True)
    OUTPUT.write_text(json.dumps({"cases": results, "cwd": str(ROOT), "python": sys.version}, indent=2) + "\n",
                      encoding="utf-8")
    print("evidence", OUTPUT, flush=True)


if __name__ == "__main__":
    main()
