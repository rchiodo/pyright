import os
import sys

here_dir = os.path.normcase(os.path.dirname(os.path.abspath(__file__)))
sys.path = [p for p in sys.path if os.path.normcase(os.path.abspath(p or os.getcwd())) != here_dir]

import ast
import hashlib
import importlib.metadata
import io
import json
import subprocess
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(r"Q:\src\primer-cmp\base\projects\mkdocs")
COORDINATOR = Path(r"C:\Users\rchiodo\.copilot\session-state\197f2477-27db-4a06-ab42-52d16e0fa834\files")
DEPS = COORDINATOR / "mkdocs-runtime-deps"
PROBE = COORDINATOR / "mkdocs_weak_property_probe.py"
sys.path.insert(0, str(ROOT))
sys.path.append(str(DEPS))
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import markdown
import mkdocs
import yaml
import yaml_env_tag
from mkdocs.contrib.search.search_index import SearchIndex
from mkdocs.structure.files import File
from mkdocs.structure.pages import Page
from mkdocs.tests.structure.page_tests import load_config
from mkdocs.utils import weak_property


TESTS = (
    "mkdocs.tests.structure.page_tests.PageTests.test_page_edit_url",
    "mkdocs.tests.structure.page_tests.PageTests.test_page_edit_url_custom_from_file",
    "mkdocs.tests.structure.page_tests.PageTests.test_predefined_page_title",
    "mkdocs.tests.structure.page_tests.PageTests.test_page_title_from_markdown",
    "mkdocs.tests.structure.page_tests.PageTests.test_page_title_from_meta",
    "mkdocs.tests.search_tests.SearchIndexTests.test_create_search_index",
)
watch = {
    os.path.normcase(str(ROOT / "mkdocs" / "contrib" / "search" / "search_index.py")): {75},
    os.path.normcase(str(ROOT / "mkdocs" / "structure" / "pages.py")): {186, 190},
}
visits = []


def trace_file(frame, event, arg):
    if event == "line" and frame.f_lineno in watch[os.path.normcase(frame.f_code.co_filename)]:
        value = frame.f_locals["page"].title if frame.f_lineno == 75 else frame.f_locals["src_uri"]
        visits.append({
            "file": frame.f_code.co_filename, "line": frame.f_lineno,
            "type": f"{type(value).__module__}.{type(value).__qualname__}", "value": repr(value),
        })
    return trace_file


def trace_calls(frame, event, arg):
    if event == "call" and os.path.normcase(frame.f_code.co_filename) in watch:
        return trace_file
    return None


def execute_tests(traced):
    suite = unittest.defaultTestLoader.loadTestsFromNames(TESTS)
    stream = io.StringIO()
    if traced:
        sys.settrace(trace_calls)
    try:
        result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    finally:
        sys.settrace(None)
    return {
        "traced": traced, "tests_run": result.testsRun,
        "failures": [(str(test), text) for test, text in result.failures],
        "errors": [(str(test), text) for test, text in result.errors],
        "skipped": [(str(test), reason) for test, reason in result.skipped],
        "output": stream.getvalue(),
    }


plain = execute_tests(False)
traced = execute_tests(True)
assert plain["tests_run"] == traced["tests_run"] == len(TESTS), (plain, traced)
assert not plain["failures"] and not plain["errors"] and not plain["skipped"], plain
assert not traced["failures"] and not traced["errors"] and not traced["skipped"], traced
assert {item["line"] for item in visits} == {75, 186, 190}
assert all(item["type"] == "builtins.str" for item in visits), visits

cfg = load_config(repo_url="https://github.com/mkdocs/mkdocs")
source_file = File("guide.md", cfg.docs_dir, cfg.site_dir, cfg.use_directory_urls)
page = Page(None, source_file, cfg)
assert page.title is None and source_file.edit_uri == "guide.md"
page.markdown = "# Overview"
page.meta["title"] = "Overview"
page.content = "<p>Hello</p>"
index = SearchIndex(indexing="titles")
index.add_entry_from_context(page)
assert index._entries[0]["title"] == "Overview"
page.title = "Override"
assert page.title == "Override"
del page.title
assert page.title == "Overview"
source_file.edit_uri = None
page._set_edit_url("https://example.com/", "edit/")
assert page.edit_url is None

numeric_file = File("number.md", None, cfg.site_dir, cfg.use_directory_urls)
numeric_file.content_string = "---\ntitle: 42\n---\n# Section\n"
numeric_page = Page(None, numeric_file, cfg)
numeric_page.read_source(cfg)
numeric_page.content = "<p>Hello</p>"
numeric_meta = numeric_page.title
assert numeric_meta == 42
numeric_index = SearchIndex(indexing="titles")
numeric_index.add_entry_from_context(numeric_page)
assert numeric_index._entries[0]["title"] == 42
source_file.edit_uri = 42
try:
    page._set_edit_url("https://example.com/", "edit/")
except TypeError as error:
    bad_edit = {"type": type(error).__name__, "message": str(error)}
else:
    raise AssertionError("Invalid integer edit_uri unexpectedly worked")

tree = ast.parse(PROBE.read_text(encoding="utf-8"), filename=str(PROBE))
classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name in ("MarkedProperty", "Owner")]
assert len(classes) == 2
module = ast.fix_missing_locations(ast.Module(body=classes, type_ignores=[]))
namespace = {"weak_property": weak_property}
exec(compile(module, str(PROBE), "exec"), namespace)
owner = namespace["Owner"]()
assert namespace["Owner"].label is namespace["Owner"].__dict__["label"]
assert namespace["Owner"].label.marker() == "marker" and owner.label == "label"

result = {
    "fixture": str(ROOT),
    "fixture_revision": subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
    "fixture_status": subprocess.check_output(["git", "-C", str(ROOT), "--no-pager", "status", "--short"], text=True),
    "interpreter": sys.executable, "python_version": sys.version,
    "session_deps": str(DEPS), "markdown_version": markdown.__version__, "markdown_path": markdown.__file__,
    "mkdocs_source_path": mkdocs.__file__,
    "mkdocs_distribution_version": importlib.metadata.version("mkdocs"),
    "mkdocs_distribution_path": str(importlib.metadata.distribution("mkdocs").locate_file("")),
    "yaml_path": yaml.__file__, "yaml_env_tag_path": yaml_env_tag.__file__,
    "test_names": TESTS, "tests_untraced": plain, "tests_traced": traced, "visits": visits,
    "controls": {
        "page_and_file_class_access_are_descriptors": (
            Page.title is Page.__dict__["title"] and File.edit_uri is File.__dict__["edit_uri"]
        ),
        "page_title_from_string_metadata": "Overview",
        "page_override_and_restore": True, "file_uri_none_skips_edit_url": True,
        "constructed_yaml_numeric_title": {
            "type": type(numeric_meta).__name__, "value": numeric_meta,
            "search_index_title": numeric_index._entries[0]["title"],
        },
        "invalid_integer_edit_uri": bad_edit,
        "constructed_descriptor_subclass": {
            "class_descriptor_type": type(namespace["Owner"].label).__name__,
            "class_marker": namespace["Owner"].label.marker(), "instance_value": owner.label,
        },
    },
    "witness_sha256": hashlib.sha256(PROBE.read_bytes()).hexdigest(),
    "scope": (
        "Unchanged fixture tests plus constructed controls. Numeric YAML title and integer edit_uri "
        "are dynamic inputs outside the annotated string/None expectations."
    ),
}
path = HERE / "mkdocs-weak-property-independent-runtime.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("saved", path, "tests", plain["tests_run"], "visits", len(visits))
