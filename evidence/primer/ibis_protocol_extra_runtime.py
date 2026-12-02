import json
import sys


def generator():
    yield 1


def wrong_iterator():
    return iter((1,))


def consume_labels(values):
    return [value.upper() for value in values]


def consume_boolean_values(values):
    return [value.bit_count() for value in values]


observed = {"python": sys.version}
assert generator().send(None) == 1
for label, operation in {
    "iterator_has_no_send": lambda: wrong_iterator().send(None),
    "non_string_label": lambda: consume_labels(iter((1,))),
    "optional_boolean": lambda: consume_boolean_values(map(lambda value: value, [True, None])),
    "non_pair_update": lambda: {}.update(["x"]),
}.items():
    try:
        operation()
    except (AttributeError, TypeError, ValueError) as error:
        observed[label] = {"type": type(error).__name__, "message": str(error)}
    else:
        raise AssertionError(f"{label} unexpectedly succeeded")
assert consume_labels(["a"]) == ["A"]
assert consume_boolean_values(map(bool, [0, 1])) == [0, 1]
valid_pairs = {}
valid_pairs.update([("x", 1)])
assert valid_pairs == {"x": 1}
observed["valid_controls"] = True
print(json.dumps(observed, indent=2))
