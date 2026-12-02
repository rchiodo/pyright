import inspect
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\django")
sys.path.insert(0, str(ROOT))

from django.conf import settings

settings.configure(
    SECRET_KEY="test-only",
    INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.admin"],
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    USE_I18N=False,
)

import django

django.setup()

from django.contrib.admin.sites import AdminSite
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminPasswordChangeForm
from django.contrib.auth.models import User
from django.test.runner import DiscoverRunner, ParallelTestSuite
from django.test.utils import NullTimeKeeper


assert UserAdmin.change_password_form is AdminPasswordChangeForm
assert DiscoverRunner.test_suite is unittest.TestSuite
assert DiscoverRunner.parallel_test_suite is ParallelTestSuite

events = []
admin_source = str(ROOT / r"django\contrib\auth\admin.py").casefold()
runner_source = str(ROOT / r"django\test\runner.py").casefold()


def trace(frame, event, arg):
    if event != "line":
        return trace
    source = frame.f_code.co_filename.casefold()
    if source == admin_source and frame.f_lineno == 207:
        form = frame.f_locals["form"]
        assert isinstance(form, AdminPasswordChangeForm) and isinstance(form.base_fields, dict)
        events.append({"file": source, "line": frame.f_lineno, "receiver": type(form).__name__})
    elif (
        source == runner_source
        and frame.f_code.co_name == "run_tests"
        and frame.f_lineno in (1087, 1090, 1094)
    ):
        suite = frame.f_locals["suite"]
        assert type(suite) in (unittest.TestSuite, ParallelTestSuite)
        events.append({"file": source, "line": frame.f_lineno, "receiver": type(suite).__name__})
    return trace


class UserStub:
    def has_usable_password(self):
        return True

    def get_username(self):
        return "example"


class RunnerStub(DiscoverRunner):
    def __init__(self, suite):
        self.suite = suite
        self.time_keeper = NullTimeKeeper()

    def setup_test_environment(self):
        pass

    def teardown_test_environment(self):
        pass

    def build_suite(self, labels):
        return self.suite

    def get_databases(self, suite):
        return {"example": True, "other": False}

    def setup_databases(self, **kwargs):
        assert kwargs["serialized_aliases"] == {"example"}
        return None

    def teardown_databases(self, old_config):
        pass

    def run_checks(self, databases):
        pass

    def run_suite(self, suite):
        assert suite.used_aliases == {"example", "other"}
        return SimpleNamespace(failures=[], errors=[], unexpectedSuccesses=[])


admin = UserAdmin(User, AdminSite())
admin.get_object = lambda request, object_id: UserStub()
admin.has_change_permission = lambda request, obj: True
admin.admin_site.each_context = lambda request: {}
request = SimpleNamespace(method="GET", POST={}, GET={})
sys.settrace(trace)
try:
    response = inspect.unwrap(UserAdmin.user_change_password)(admin, request, "1")
    assert response.status_code == 200
    assert list(response.context_data["adminForm"].form.base_fields) == ["password1", "password2"]
    for suite in (unittest.TestSuite(), ParallelTestSuite([], processes=1)):
        assert RunnerStub(suite).run_tests([]) == 0
        assert suite.serialized_aliases == {"example"}
        assert suite.used_aliases == {"example", "other"}
finally:
    sys.settrace(None)

from runtime_record_targets import select_records

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("django-aliases", audit["projects"]["django"]["records"])
assert len(records) == 7
assert all(
    (item["file"] == admin_source and item["start"]["line"] == 207)
    or (item["file"] == runner_source and item["start"]["line"] in (1087, 1090, 1094))
    for item in records
)
matches = []
for record in records:
    if record["file"] == admin_source:
        receiver = "AdminPasswordChangeForm"
    elif 'class "ParallelTestSuite"' in record["new_message"]:
        receiver = "ParallelTestSuite"
    else:
        assert 'class "TestSuite"' in record["new_message"]
        receiver = "TestSuite"
    witnesses = [
        item
        for item in events
        if item["file"] == record["file"]
        and item["line"] == record["start"]["line"]
        and item["receiver"] == receiver
    ]
    assert witnesses, record
    assert record["kind"] == "changed"
    matches.append({"record": record, "events": witnesses})

output = FILES / "django-aliases-runtime.json"
output.write_text(
    json.dumps(
        {
            "matches": matches,
            "limitation": (
                "The original methods ran with stubbed requests and test-runner services. "
                "The password view decorators and full application were not exercised. "
                "The suite witnesses cover Django's default classes, not custom subclasses."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(matches)} changed diagnostics at original Django code lines; saved {output}")
