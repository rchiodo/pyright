"""Execute the pinned distribution methods without Optuna's unrelated package initializer."""
import json
import pathlib
import sys
import types
import warnings

root = pathlib.Path(r"Q:\src\primer-cmp\base\projects\optuna")
folder = pathlib.Path(__file__).parent
sys.path.pop(0)
package = types.ModuleType("optuna")
package.__path__ = [str(root / "optuna")]
sys.modules["optuna"] = package
import optuna.distributions as d

records = [r for r in json.loads((folder / "attributed.json").read_text(encoding="utf-8"))
           if r["attr"] == "3a024b2f4" and r["proj"] == "optuna"
           and r["file"] == "optuna/distributions.py"]
by_line = {}
for record in records:
    by_line.setdefault(record["line"], []).append(record["id"])
events = []


def trace(frame, event, arg):
    if (event == "line" and pathlib.Path(frame.f_code.co_filename) == root / "optuna" / "distributions.py"
            and frame.f_lineno in by_line):
        obj = frame.f_locals.get("self")
        local_dict = frame.f_locals.get("d")
        for record_id in by_line[frame.f_lineno]:
            events.append({"id": record_id, "instance_type": type(obj).__name__,
                           "instance_dict_type": type(obj.__dict__).__name__,
                           "local_dict_type": type(local_dict).__name__ if local_dict is not None else None})
    return trace


with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    cases = [d.FloatDistribution(0, 1), d.UniformDistribution(0, 1),
             d.LogUniformDistribution(1, 2), d.DiscreteUniformDistribution(0, 10, 1),
             d.IntUniformDistribution(0, 10), d.IntLogUniformDistribution(1, 10)]
    sys.settrace(trace)
    results = [case._asdict() for case in cases]
    sys.settrace(None)
assert all(type(result) is dict for result in results)
assert {event["id"] for event in events} == {record["id"] for record in records}
assert all(event["instance_dict_type"] == "dict" and
           event["local_dict_type"] in (None, "dict") for event in events)
(folder / "optuna_dict_audit.json").write_text(json.dumps(events, indent=1), encoding="utf-8")
print("all", len(records), "diagnostic locations executed; instance/copy dictionaries are mutable dicts")
for case, result in zip(cases, results):
    print(type(case).__name__, result)
