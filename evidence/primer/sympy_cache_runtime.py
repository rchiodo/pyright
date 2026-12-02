import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import types


state = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\sympy")
sentinel = "PYRIGHT_CACHE_COMPARISON_SENTINEL"

if len(sys.argv) > 1 and sys.argv[1] == "--child":
    if sys.argv[2] == "full":
        version = types.ModuleType("sympy._version")
        version.__version__ = "0+primer"
        version.__commit_id__ = None
        sys.modules["sympy._version"] = version
        sys.path.insert(0, str(project))
        from sympy.core import cache
    else:
        spec = importlib.util.spec_from_file_location("cache_isolated", project / "sympy" / "core" / "cache.py")
        assert spec is not None and spec.loader is not None
        cache = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cache)

    assert sentinel not in os.environ
    missing = cache._getenv(sentinel)
    defaulted = cache._getenv(sentinel, "fallback")
    os.environ[sentinel] = ""
    empty = cache._getenv(sentinel, "fallback")
    os.environ[sentinel] = "UnMiXeD"
    present = cache._getenv(sentinel, "fallback")
    os.environ.pop(sentinel)
    assert missing is None and defaulted == "fallback" and empty == "" and present == "UnMiXeD"
    assert isinstance(cache.scs, str) and isinstance(cache.USE_CACHE, str)
    invalid = cache._getenv(sentinel, "not-an-integer")
    try:
        int(invalid)
    except ValueError as error:
        invalid_result = type(error).__name__
    else:
        raise AssertionError("A non-numeric string unexpectedly parsed as an integer")
    print(json.dumps({
        "use_cache": cache.USE_CACHE,
        "scs": cache.scs,
        "cache_size": cache.SYMPY_CACHE_SIZE,
        "missing_without_default": missing,
        "missing_with_default": defaulted,
        "empty_environment_value": empty,
        "present_environment_value": present,
        "invalid_integer": invalid_result,
    }))
    sys.exit(0)

cases = {
    "unset": ({}, {"use_cache": "yes", "scs": "1000", "cache_size": 1000}),
    "yes_zero": (
        {"SYMPY_USE_CACHE": "YeS", "SYMPY_CACHE_SIZE": "0"},
        {"use_cache": "yes", "scs": "0", "cache_size": 0},
    ),
    "no_none": (
        {"SYMPY_USE_CACHE": "no", "SYMPY_CACHE_SIZE": "NoNe"},
        {"use_cache": "no", "scs": "NoNe", "cache_size": None},
    ),
    "debug_twelve": (
        {"SYMPY_USE_CACHE": "debug", "SYMPY_CACHE_SIZE": "12"},
        {"use_cache": "debug", "scs": "12", "cache_size": 12},
    ),
}
outputs = {}
for name, (variables, expected) in cases.items():
    environment = dict(os.environ)
    for key in ("SYMPY_USE_CACHE", "SYMPY_CACHE_SIZE", sentinel, "PYTHONHOME"):
        environment.pop(key, None)
    environment.update(variables)
    expression = f"import runpy; runpy.run_path({str(Path(__file__).resolve())!r}, run_name='__main__')"
    outputs[name] = {"environment_overrides": variables}
    for mode in ("isolated", "full"):
        command = [sys.executable, "-B", "-c", expression, "--child", mode]
        result = subprocess.run(command, cwd=project, env=environment, capture_output=True, encoding="utf-8")
        if name == "debug_twelve" and mode == "full":
            assert result.returncode and "TypeError: unhashable type: 'StdFactKB'" in result.stderr
            outputs[name][mode] = {"command": command, "exit_code": result.returncode, "stderr": result.stderr}
            continue
        if result.returncode or result.stderr:
            raise RuntimeError(f"{name} {mode} failed ({result.returncode}): {result.stderr}")
        observed = json.loads(result.stdout)
        assert all(observed[key] == value for key, value in expected.items()), (name, mode, observed)
        outputs[name][mode] = {"command": command, "exit_code": result.returncode, "result": observed}
output = {
    "fixture": str(project),
    "python": sys.version,
    "version_injected_in_memory": True,
    "cases": outputs,
    "limitations": [
        "The guarantee follows from os.environ's string values and the actual _getenv wrapper, not from four examples alone.",
        "A string environment variable can still be non-numeric: removing a possible-None int diagnostic does not establish that every value parses.",
        "Each environment is checked with the original cache.py loaded as an isolated module. The full SymPy import also succeeds for the first three environments; debug mode fails later in SymPy initialization on an unhashable StdFactKB, so its successful observation is isolated-module only.",
        "The fixture lacks sympy._version; it is injected in memory for full SymPy imports.",
        "Monkeypatching os.getenv or os.environ outside their normal contract is not covered.",
    ],
}
(state / "sympy-cache-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Verified four isolated cache-initialization environments and absent/present/invalid-value controls.")
print("Full import: three succeed; debug fails later on an unhashable StdFactKB.")
