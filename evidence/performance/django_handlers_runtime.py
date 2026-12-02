import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\django")
sys.path.insert(0, str(ROOT))

from django.conf import settings

settings.configure(
    SECRET_KEY="test-only",
    ROOT_URLCONF=__name__,
    INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes"],
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    USE_I18N=False,
)

import django

django.setup()

from django.core.handlers.base import BaseHandler
from django.db.models import CharField
from django.db.models.query_utils import RegisterLookupMixin
from django.http import HttpResponse
from django.test.client import RequestFactory
from django.urls import path, reverse


def sync_view(request, number):
    return HttpResponse(f"sync:{number}")


async def async_view(request, number):
    return HttpResponse(f"async:{number}")


urlpatterns = [
    path("sync/<int:number>", sync_view, name="sync"),
    path("async/<int:number>", async_view, name="async"),
]

handler_source = str(ROOT / r"django\core\handlers\base.py").casefold()
resolver_source = str(ROOT / r"django\urls\resolvers.py").casefold()
client_source = str(ROOT / r"django\test\client.py").casefold()
query_source = str(ROOT / r"django\db\models\query_utils.py").casefold()
events = []


def trace(frame, event, arg):
    if event != "line":
        return trace
    source = frame.f_code.co_filename.casefold()
    line = frame.f_lineno
    if source == handler_source and frame.f_code.co_name in ("_get_response", "_get_response_async"):
        if line in (197, 250, 254):
            callback = frame.f_locals["wrapped_callback"]
            kwargs = frame.f_locals["callback_kwargs"]
            assert callable(callback) and isinstance(kwargs, dict)
            events.append(
                {"file": source, "line": line, "callable": True, "kwargs_type": type(kwargs).__name__}
            )
    elif source == resolver_source and frame.f_code.co_name == "_populate" and line == 548:
        patterns = frame.f_locals["self"].url_patterns
        assert isinstance(patterns, (list, tuple))
        events.append({"file": source, "line": line, "receiver": type(patterns).__name__})
    elif source == client_source and frame.f_code.co_name == "post" and line == 502:
        value = frame.f_locals["post_data"]
        assert isinstance(value, bytes)
        events.append({"file": source, "line": line, "post_data": type(value).__name__})
    return trace


handler = BaseHandler()
handler._view_middleware = []
handler._template_response_middleware = []
handler._exception_middleware = []
factory = RequestFactory()

sys.settrace(trace)
try:
    sync_request = SimpleNamespace(path_info="/sync/4")
    assert handler._get_response(sync_request).content == b"sync:4"
    wrapped_request = SimpleNamespace(path_info="/sync/5")
    assert asyncio.run(handler._get_response_async(wrapped_request)).content == b"sync:5"
    async_request = SimpleNamespace(path_info="/async/6")
    assert asyncio.run(handler._get_response_async(async_request)).content == b"async:6"
    assert reverse("sync", kwargs={"number": 7}) == "/sync/7"

    multipart = factory.post("/submit", {"answer": "yes"})
    assert multipart.body and isinstance(multipart.body, bytes)
    json_request = factory.post("/submit", {"answer": 42}, content_type="application/json")
    assert json_request.body == b'{"answer": 42}'
    plain = factory.post("/submit", "hello", content_type="text/plain")
    assert plain.body == b"hello"
    for data in (b"bytes", "text", {"x": 1}, ["x"], ("x",)):
        assert isinstance(factory.generic("POST", "/submit", data).body, bytes)
finally:
    sys.settrace(None)

assert isinstance(RegisterLookupMixin.__dict__["get_class_lookups"], classmethod)
assert isinstance(CharField.get_class_lookups(), dict)
assert isinstance(CharField().get_lookups(), dict)

targets = {
    (handler_source, 197),
    (handler_source, 250),
    (handler_source, 254),
    (resolver_source, 548),
    (client_source, 502),
    (query_source, 279),
}
seen = {(event["file"], event["line"]) for event in events}
assert targets - {(query_source, 279)} <= seen, (seen, targets - seen)
from runtime_record_targets import select_records

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("django-handlers", audit["projects"]["django"]["records"])
assert len(records) == 7 and all((item["file"], item["start"]["line"]) in targets for item in records)

output = FILES / "django-handlers-runtime.json"
output.write_text(
    json.dumps(
        {
            "records": records,
            "events": events,
            "classmethod": "RegisterLookupMixin.get_class_lookups is a working classmethod",
            "limitation": (
                "The original handlers used Django's URL resolver and minimal settings, "
                "with middleware disabled. Other probes exercised default framework "
                "classes, not custom subclasses or a full Django application."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(records)} Django changes with runtime witnesses; saved {output}")
