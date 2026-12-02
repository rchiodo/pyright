import collections
import hashlib
import json
import pathlib
import sys


here = pathlib.Path(__file__).parent
project = pathlib.Path(r"Q:\src\primer-cmp\base\projects\spack")
record = next(r for r in json.loads((here / "verification.json").read_text(encoding="utf-8-sig")) if r["id"] == 256)
assert (record["proj"], record["file"], record["line"], record["col"], record["attr"], record["kind"]) == (
    "spack", "lib/spack/spack/package_base.py", 836, 25, "4975f4534", "removed",
)


def signature(d):
    return (d["file"].lower(), json.dumps(d["range"], sort_keys=True), d["severity"], d.get("rule"), d["message"])


replays = {}
for sha, count in (("a28cce407", 1), ("373ab6471", 1), ("4975f4534", 0), ("2981f9f1c", 0)):
    payload = json.loads((here / f"spack-fullnames-{sha}.json").read_text(encoding="utf-8-sig"))
    assert payload["summary"]["filesAnalyzed"] == 1
    diagnostics = payload["generalDiagnostics"]
    hits = [
        d for d in diagnostics
        if d["file"].lower().endswith(r"spack\package_base.py")
        and d["range"]["start"] == {"line": 835, "character": 24}
        and d.get("rule") == "reportAttributeAccessIssue" and d["message"] == record["old"]
    ]
    assert len(hits) == count, (sha, len(hits))
    replays[sha] = collections.Counter(map(signature, diagnostics))

parent, commit = replays["373ab6471"], replays["4975f4534"]
assert sum((parent - commit).values()) == 1 and not (commit - parent)

sys.dont_write_bytecode = True
sys.path.insert(0, str(project / "lib" / "spack"))
from spack.package_base import PackageBase

base = type("SelectedBase", (PackageBase,), {
    "__module__": "spack.pkg.builtin.base", "fullname": "builtin.base",
})
child = type("SelectedChild", (base,), {
    "__module__": "spack.pkg.builtin.child", "fullname": "builtin.child",
})
instance = object.__new__(child)
observed = []


def trace(frame, event, arg):
    if event == "line" and frame.f_code.co_filename.lower() == str(project / "lib/spack/spack/package_base.py").lower() and frame.f_lineno == 836:
        cls = frame.f_locals["cls"]
        observed.append({"is_class": isinstance(cls, type), "is_child": cls is child})
    return trace


try:
    sys.settrace(trace)
    class_result = child.fullnames
    class_hits = len(observed)
    instance_result = instance.fullnames
finally:
    sys.settrace(None)
assert class_result == instance_result == ["builtin.child", "builtin.base"]
assert class_hits > 0 and len(observed) > class_hits
assert all(event == {"is_class": True, "is_child": True} for event in observed)
assert type(PackageBase.__dict__["fullnames"]).__name__ == "classproperty"
result = {
    "id": 256,
    "replay_exact_matches": {"a28cce407": 1, "373ab6471": 1, "4975f4534": 0, "2981f9f1c": 0},
    "selected_file_parent_commit_delta": {"added": 0, "removed": 1},
    "class_result": class_result, "instance_result": instance_result, "class_hits": class_hits,
    "line_observations": observed,
    "source_sha256": hashlib.sha256((project / "lib/spack/spack/package_base.py").read_bytes()).hexdigest(),
    "limitations": "Synthetic subclass hierarchy; no original Spack test; mechanism of inference transition not isolated.",
}
(here / "spack-fullnames-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Exact removal and actual classproperty execution on class and instance verified.")
