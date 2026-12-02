import json
import sys
from pathlib import Path


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\django")
sys.path.insert(0, str(ROOT))

from django.conf import settings

settings.configure(
    SECRET_KEY="test-only",
    INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes"],
    DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    USE_I18N=False,
)

import django

django.setup()

from django.db.migrations.operations.base import Operation
from django.db.migrations.operations.fields import FieldOperation
from django.db.migrations.operations.models import ModelOperation
from django.db.models import Model
from django.db.models.base import DJANGO_VERSION_PICKLE_KEY
from django.db.models.signals import ModelSignal
from django.forms.utils import ErrorList


class Index:
    def __init__(self, value):
        self.value = value

    def __index__(self):
        return self.value


errors = ErrorList(["a", "b"], renderer=object())
errors.insert(Index(1), "x")
assert list(errors) == ["a", "x", "b"]
assert errors.pop(Index(1)) == "x"
native = ["a", "b"]
native.insert(Index(1), "x")
assert native.pop(Index(1)) == "x"


class ModelInstance(Model):
    class Meta:
        app_label = "diagnostic_probe"


instance = ModelInstance()
Model.__setstate__(instance, {DJANGO_VERSION_PICKLE_KEY: django.__version__, "value": "ok"})
assert type(instance.__dict__) is dict and instance.value == "ok"


class OtherOperation(Operation):
    def references_field(self, model_name, name, app_label):
        return False

    def references_model(self, name, app_label):
        return False


other = OtherOperation()
reductions = []
for operation in (FieldOperation("Book", "title"), ModelOperation("Book")):
    assert operation.reduce(other, "app") is True
    operation.elidable = True
    result = operation.reduce(other, "app")
    assert result == [other] and not isinstance(other, type(operation))
    reductions.append({"operation": type(operation).__name__, "other": type(other).__name__})


def receiver(sender, **kwargs):
    pass


class Sender:
    pass


class Apps:
    def __init__(self):
        self.calls = []

    def lazy_model_operation(self, callback, model):
        self.calls.append((callback, model))


signal = ModelSignal()
signal.connect(receiver, sender=Sender, weak=False)
assert signal.disconnect(receiver, sender=Sender) is True
assert signal.disconnect(receiver, sender=Sender) is False
apps = Apps()
assert signal.disconnect(receiver, sender="demo.Widget", apps=apps) is None
assert len(apps.calls) == 1 and apps.calls[0][1] == ("demo", "widget")

targets = {
    (str(ROOT / r"django\forms\utils.py").casefold(), 141),
    (str(ROOT / r"django\db\models\base.py").casefold(), 653),
    (str(ROOT / r"django\db\migrations\operations\fields.py").casefold(), 69),
    (str(ROOT / r"django\db\migrations\operations\models.py").casefold(), 32),
    (str(ROOT / r"django\db\models\signals.py").casefold(), 36),
}
from runtime_record_targets import select_records

audit = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = select_records("django-expected", audit["projects"]["django"]["records"])
assert len(records) == 6 and all((item["file"], item["start"]["line"]) in targets for item in records)

output = FILES / "django-expected-runtime.json"
output.write_text(
    json.dumps(
        {
            "records": records,
            "observations": {
                "error_list_insert_and_pop": "custom __index__ object accepted by ErrorList and list",
                "model_setstate": "original Model.__setstate__ updated an instance dictionary",
                "reductions": reductions,
                "signal_disconnect": [True, False, None],
            },
            "limitation": (
                "The original methods ran with representative arguments and a stub "
                "lazy-app registry, not a full Django application or test suite."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
print(f"Verified {len(records)} Django changes with runtime witnesses; saved {output}")
