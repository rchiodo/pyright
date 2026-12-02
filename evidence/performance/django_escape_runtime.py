import json
import sys
from pathlib import Path


ROOT = Path(r"Q:\perfbench\projects\django")
sys.path.insert(0, str(ROOT))
from django.core.management.commands.makemessages import BuildFile, TranslatableFile


item = BuildFile(None, "django", TranslatableFile(".", "demo.html", None))
assert item.is_templatized
assert isinstance(item.work_path, str) and isinstance(item.path, str)
original = f"#: {item.work_path}:3\n"
result = item.postprocess_messages(original)
assert result == f"#: {item.path}:3\n"

output = Path(__file__).with_name("django-escape-runtime.json")
output.write_text(
    json.dumps({"work_path": item.work_path, "original": original, "result": result}, indent=2),
    encoding="utf-8",
)
print(f"Django postprocessing succeeded with a string work_path; saved {output}")
