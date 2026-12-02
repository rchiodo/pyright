from itertools import permutations, repeat
import json
from operator import is_not
import os
from pathlib import Path
import sys


sys.path = [p for p in sys.path if Path(p).resolve() != Path(__file__).resolve().parent]
project = os.environ["PRIMER_PROJECT"]
sys.path.insert(0, str(Path(r"Q:\src\primer-cmp\base\projects") / project))
if project == "parso":
    from parso.utils import PythonVersionInfo

    class Other:
        def __eq__(self, value):
            return False

        def __lt__(self, value):
            return "custom"

    value = PythonVersionInfo(3, 10)
    assert value > (3, 9)
    assert (value > object()) == (3, 10)
    assert (value > (Other(), 0)) == "custom"
    try:
        value > (3,)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected malformed version tuple to fail")
    result = {"ordinary_bool": True, "non_tuple_returns_tuple": True, "custom_returns_string": True, "bad_length_raises": True}
else:
    assert project == "more-itertools"
    from more_itertools import derangements

    for r in (0, 1, 2, 3):
        indices = tuple(range(3))
        groups = list(map(map, repeat(is_not), repeat(indices), permutations(indices, r=r)))
        assert all(type(item) is bool for group in groups for item in group)
        selectors = list(map(all, map(map, repeat(is_not), repeat(indices), permutations(indices, r=r))))
        expected = [all(a is not b for a, b in zip(indices, item)) for item in permutations(indices, r=r)]
        assert selectors == expected and all(type(value) is bool for value in selectors)
        assert list(derangements(("A", "B", "C"), r=r)) == [
            item for item, keep in zip(permutations(("A", "B", "C"), r=r), expected) if keep
        ]
    try:
        all(True)
    except TypeError:
        pass
    else:
        raise AssertionError("Expected all(True) to fail")
    result = {"four_original_map_shapes": True, "derangements_match_generator": True, "all_bool_raises": True}
print(json.dumps({"project": project, "python": sys.version, "checks": result}))
