import ast
import copy
import hashlib
import json
import logging
import socket
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError, ExtractorError


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = ROOT / r"homeassistant\components\media_extractor\__init__.py"
CONSTANTS = ROOT / r"homeassistant\components\media_extractor\const.py"
LEDGER = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record for record in LEDGER["projects"]["homeassistant"]["records"]
    if record["file"].endswith(r"\homeassistant\components\media_extractor\__init__.py")
    and record["start"]["line"] in {61, 186}
]
assert len(records) == 2
assert all(record["verdict"] == "verified message refinement" and not record["pairing_ambiguous"] for record in records)
assert version("yt-dlp") == "2024.12.23"
package_source = Path(sys.modules["yt_dlp.YoutubeDL"].__file__)
assert package_source.is_relative_to(FILES / "homeassistant-ytdlp-deps")

source_tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
setup = next(node for node in source_tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "async_setup")
service = next(node for node in setup.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "extract_media_url")
extract_info = next(node for node in service.body if isinstance(node, ast.FunctionDef) and node.name == "extract_info")
owner = next(node for node in source_tree.body if isinstance(node, ast.ClassDef) and node.name == "MediaExtractor")
methods = [
    next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == name)
    for name in ("__init__", "get_media_url", "get_stream_selector")
]
module = ast.Module(
    body=[
        ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
        copy.deepcopy(extract_info),
        ast.ClassDef(
            name="MediaExtractor",
            bases=[],
            keywords=[],
            body=copy.deepcopy(methods),
            decorator_list=[],
        ),
    ],
    type_ignores=[],
)
ast.fix_missing_locations(module)

logger = logging.getLogger("homeassistant.components.media_extractor.probe")
logger.addHandler(logging.NullHandler())
logger.propagate = False
captured = []


def factory(params):
    observed = {
        key: "logging.Logger" if key == "logger" else "<temporary-cookie-file>" if key == "cookiefile" else value
        for key, value in params.items()
    }
    ydl = YoutubeDL(params)
    assert ydl.params["quiet"] is True and ydl.params["logger"] is logger
    ydl.to_screen("selected debug path")
    ydl.report_warning("selected warning path")
    ydl.to_stderr("selected error path")
    calls = []

    def fake_extract(url, **kwargs):
        calls.append({"method": "extract_info", "url": url, "kwargs": kwargs})
        return {"url": "https://example.invalid/stream"}

    def fake_process(result, **kwargs):
        calls.append({"method": "process_ie_result", "format": ydl.params["format"], "kwargs": kwargs})
        return result

    ydl.extract_info = fake_extract
    ydl.process_ie_result = fake_process
    captured.append({"options": observed, "calls": calls})
    return ydl


namespace = {
    "YoutubeDL": factory,
    "_LOGGER": logger,
    "Any": Any,
    "cast": cast,
    "Path": Path,
    "ATTR_FORMAT_QUERY": "format_query",
    "ATTR_URL": "url",
    "ATTR_MEDIA_CONTENT_ID": "media_content_id",
    "DownloadError": DownloadError,
    "ExtractorError": ExtractorError,
    "MEDownloadException": type("MEDownloadException", (Exception,), {}),
    "MEQueryException": type("MEQueryException", (Exception,), {}),
}
exec(compile(module, str(SOURCE), "exec"), namespace)
service_function = namespace["extract_info"]
extractor_type = namespace["MediaExtractor"]
target_codes = {service_function.__code__, extractor_type.get_stream_selector.__code__}


def run_observed(call):
    lines = []

    def trace(frame, event, argument):
        if frame.f_code in target_codes and event == "line" and frame.f_lineno in {61, 186}:
            lines.append(frame.f_lineno)
        return trace

    old_trace = sys.gettrace()
    try:
        sys.settrace(trace)
        result = call()
    finally:
        sys.settrace(old_trace)
    return result, lines


namespace["call"] = SimpleNamespace(
    data={"format_query": "bestaudio", "url": "https://example.invalid/input"}
)
with patch.object(socket.socket, "connect", side_effect=AssertionError("network must not be used")):
    service_result, service_lines = run_observed(service_function)
    assert service_lines == [61] and service_result == {"url": "https://example.invalid/stream"}
    with tempfile.TemporaryDirectory(prefix="ytdlp-witness-", dir=FILES) as config_dir:
        hass = SimpleNamespace(config=SimpleNamespace(config_dir=config_dir))
        extractor = extractor_type(hass, {}, {"media_content_id": "https://example.invalid/input"})
        no_cookie_selector, no_cookie_lines = run_observed(extractor.get_stream_selector)
        assert no_cookie_lines == [186]
        assert no_cookie_selector("bestaudio") == "https://example.invalid/stream"
        cookie = Path(config_dir) / "media_extractor" / "cookies.txt"
        cookie.parent.mkdir()
        cookie.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
        with_cookie_selector, with_cookie_lines = run_observed(extractor.get_stream_selector)
        assert with_cookie_lines == [186]
        assert with_cookie_selector("best") == "https://example.invalid/stream"

assert len(captured) == 3
assert captured[0]["options"] == {"quiet": True, "logger": "logging.Logger", "format": "bestaudio"}
assert captured[1]["options"] == {"quiet": True, "logger": "logging.Logger"}
assert captured[2]["options"] == {"quiet": True, "logger": "logging.Logger", "cookiefile": "<temporary-cookie-file>"}
assert captured[0]["calls"] == [{
    "method": "extract_info",
    "url": "https://example.invalid/input",
    "kwargs": {"download": False, "process": False},
}]
for case, query in zip(captured[1:], ("bestaudio", "best"), strict=True):
    assert case["calls"] == [
        {"method": "extract_info", "url": "https://example.invalid/input", "kwargs": {"process": False}},
        {"method": "process_ie_result", "format": query, "kwargs": {"download": False}},
    ]

output = {
    "python_version": sys.version,
    "ytdlp_version": version("yt-dlp"),
    "ytdlp_module": str(package_source),
    "ytdlp_module_sha256": hashlib.sha256(package_source.read_bytes()).hexdigest(),
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "constants": str(CONSTANTS),
    "constants_sha256": hashlib.sha256(CONSTANTS.read_bytes()).hexdigest(),
    "records": records,
    "service_line": service_lines,
    "selector_lines": [no_cookie_lines, with_cookie_lines],
    "cases": captured,
    "limitation": (
        "The pinned yt-dlp 2024.12.23 was installed without extras in a session-local directory. "
        "The original option-building functions were extracted with a synthetic call and Home "
        "Assistant object; the real YoutubeDL constructor and selected logger methods ran, but "
        "extraction and result processing were stubbed and network connections were blocked. "
        "The temporary cookie file's existence was checked but its contents were not parsed. "
        "No original integration tests or actual media providers were exercised; successful "
        "selected constructor calls do not prove all extraction paths or the full TypedDict contract."
    ),
}
(FILES / "homeassistant-ytdlp-runtime.json").write_text(
    json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("Executed three pinned-package constructor calls at both original diagnostic spans.")
print("Extraction/result processing were stubbed; cookie contents and media providers were not exercised.")
