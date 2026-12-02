import json
import re
import sys
import tempfile
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\django")
sys.path.insert(0, str(ROOT))

from django.conf import settings

settings.configure(
    USE_TZ=True,
    USE_I18N=False,
    MEDIA_ROOT=str(FILES),
    MEDIA_URL="/",
    FILE_UPLOAD_PERMISSIONS=None,
    FILE_UPLOAD_DIRECTORY_PERMISSIONS=None,
)

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage.memory import InMemoryFileNode, InMemoryStorage
from django.core.management.commands.makemessages import write_pot_file
from django.urls.resolvers import RegexPattern, RoutePattern

from runtime_record_targets import select_records


targets = {
    (str(ROOT / r"django\core\files\storage\memory.py").casefold(), line)
    for line in (236, 246)
} | {
    (str(ROOT / r"django\urls\resolvers.py").casefold(), line)
    for line in (204, 205, 206, 325)
} | {
    (str(ROOT / r"django\core\exceptions.py").casefold(), line)
    for line in (186, 191, 215)
} | {
    (str(ROOT / r"django\core\management\commands\makemessages.py").casefold(), 192)
}
events = []


def trace(frame, event, arg):
    if event != "line":
        return trace
    key = (frame.f_code.co_filename.casefold(), frame.f_lineno)
    if key not in targets:
        return trace
    local = frame.f_locals
    observed = {"file": key[0], "line": key[1], "function": frame.f_code.co_name}
    if key[0].endswith(r"\storage\memory.py"):
        value = local["file_node"]
        observed.update(receiver=type(value).__name__, valid=isinstance(value, InMemoryFileNode))
        assert observed["valid"] and callable(value.open)
    elif key[0].endswith(r"\urls\resolvers.py"):
        value = local["self"].regex
        observed.update(receiver=type(value).__name__, valid=isinstance(value, re.Pattern))
        assert observed["valid"]
    elif key[0].endswith(r"\core\exceptions.py"):
        value = local["self"]
        observed.update(receiver=type(value).__name__, has_error_dict=hasattr(value, "error_dict"))
        assert observed["has_error_dict"]
    else:
        value = local["lines"]
        observed.update(receiver=type(value).__name__)
    events.append(observed)
    return trace


with tempfile.TemporaryDirectory(prefix="django-diagnostic-", dir=FILES) as temp:
    directory = Path(temp)
    sys.settrace(trace)
    try:
        storage = InMemoryStorage(location=str(directory))
        saved = storage._save("sample.txt", ContentFile(b"content"))
        with storage._open(saved, "rb") as stream:
            assert stream.read() == b"content"

        assert RegexPattern("^foo$", is_endpoint=True).match("foo") == ("", (), {})
        assert RegexPattern("^foo", is_endpoint=False).match("foobar") == ("bar", (), {})
        assert RoutePattern("item/<int:id>", is_endpoint=True).match("item/5") == (
            "", (), {"id": 5}
        )

        error = ValidationError({"name": ["bad"]})
        assert error.message_dict == {"name": ["bad"]}
        assert error.messages == ["bad"]
        assert "bad" in str(error)

        pot = directory / "messages.pot"
        pot.write_text("existing\n", encoding="utf-8")
        write_pot_file(str(pot), "header\n\nbody\n")
        assert pot.read_text(encoding="utf-8") == "existing\n\nbody"
        new_pot = directory / "new.pot"
        write_pot_file(str(new_pot), "charset=CHARSET\n\nbody\n")
        assert "charset=UTF-8" in new_pot.read_text(encoding="utf-8")
    finally:
        sys.settrace(None)

seen = {(event["file"], event["line"]) for event in events}
assert seen == targets, (seen, targets - seen)
audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("django-remaining", audit["projects"]["django"]["records"])
assert len(records) == 10
assert all(item["kind"] == "changed" and (item["file"], item["start"]["line"]) in targets for item in records)

output = FILES / "django-remaining-runtime.json"
output.write_text(
    json.dumps(
        {
            "matches": [
                {
                    "record": record,
                    "events": [
                        event
                        for event in events
                        if event["file"] == record["file"] and event["line"] == record["start"]["line"]
                    ],
                }
                for record in records
            ],
            "limitation": (
                "The original Django implementations were exercised with representative "
                "inputs, not through a full Django application or its full test suite."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(records)} changed diagnostics at original Django code lines; saved {output}")
