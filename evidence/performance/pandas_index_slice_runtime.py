import inspect
from pathlib import Path

import numpy as np
import pandas as pd


assert pd.__version__ == "2.2.3"
assert np.__version__ == "2.1.3"

index = pd.Index([0, "a", 1, "b", 2, "c"])
first = index[3:]
second = index[:5]
assert isinstance(first, pd.Index)
assert isinstance(first.union(second), pd.Index)
assert isinstance(second.values, np.ndarray)
for operation in ("intersection", "difference", "symmetric_difference"):
    assert isinstance(getattr(first, operation)(second, sort=False), pd.Index)
for factory in (np.array, pd.Series, list):
    assert isinstance(first.union(factory(second.values)), pd.Index)
    assert isinstance(first.intersection(factory(second.values), sort=False), pd.Index)

idx = pd.Index([1, 2, 3], dtype=object)
expected = idx[1:]
pd.testing.assert_index_equal(idx.intersection(idx[1:]), expected)
pd.testing.assert_index_equal(idx.intersection(idx[1:][::-1]), expected)
assert isinstance(idx._union(idx[1:], sort=None), np.ndarray)
assert isinstance(idx._union(idx[1:][::-1], sort=None), np.ndarray)

for method, expected in {
    "pad": [8, 7, 0],
    "backfill": [9, 8, 1],
    "nearest": [9, 7, 0],
}.items():
    reverse = pd.Index(np.arange(10))[::-1]
    np.testing.assert_array_equal(reverse.get_indexer([0, 5, 9], method=method), [9, 4, 0])
    np.testing.assert_array_equal(reverse.get_indexer([0.2, 1.8, 8.5], method=method), expected)

for dtype in (int, float):
    reverse = pd.Index(np.array([0, 1, 2, 5, 6, 7, 9, 10], dtype=dtype))[::-1]
    assert reverse.slice_locs(8, 2) == (2, 6)
    assert reverse.slice_locs(7, 3) == (2, 5)
    assert reverse.slice_locs(8.5, 1.5) == (2, 6)
    assert reverse.slice_locs(10.5, -1) == (0, 8)
    duplicates = pd.Index(np.array([10, 12, 12, 14], dtype=dtype))[::-1]
    assert duplicates.slice_locs(12, 12) == (1, 3)
    assert duplicates.slice_locs(13, 11) == (1, 3)

reverse = pd.Index(["a", "a", "b", "c", "d", "d"])[::-1]
assert reverse.slice_locs("d", "a") == (0, 6)
assert reverse.slice_locs(end="a") == (0, 6)
assert reverse.slice_locs("d", "b") == (0, 4)
assert reverse.slice_locs("c", "a") == (2, 6)
assert isinstance(pd.Index(list("bcdxy"), dtype=object)[::-1], pd.Index)

idx = pd.Index(range(3), name="foo")
pd.testing.assert_index_equal(idx.delete(1), idx[::2], exact=True)
pd.testing.assert_index_equal(idx.delete(-2), idx[::2], exact=True)
idx = pd.Index(range(4))[::-1]
other = pd.Index(range(3, 4))
assert isinstance(idx.difference(other), pd.Index)
assert isinstance(idx.difference(other, sort=False), pd.Index)
assert isinstance(idx.difference(range(10, 12), sort=None), pd.Index)
assert isinstance(pd.Index(range(3))[::-1], pd.Index)
assert isinstance(idx[::-1], pd.Index)
named = pd.Index(["a", "b"], name="asdf")
assert named.name == named[1:].name
mixed = pd.Index([1, 2, 3, "a", "b", "c"])
assert mixed[1:3].identical(pd.Index([2, 3], dtype=np.object_))

categorical = pd.Categorical(["a", "b"])
categories = categorical.categories[:1]
assert isinstance(categories, pd.Index)
assert isinstance(categories._values, np.ndarray)

wheel_source = Path(inspect.getsourcefile(pd.Index))
benchmark_source = Path(r"Q:\perfbench\projects\pandas\pandas\core\indexes\base.py")
same_source = wheel_source.read_text(encoding="utf-8") == benchmark_source.read_text(encoding="utf-8")
print("pandas:", pd.__version__, "NumPy:", np.__version__)
print("slice:", type(first).__name__, "union:", type(first.union(second)).__name__)
print("values:", type(second.values).__name__, "categorical slice:", type(categories).__name__)
print("wheel and benchmark Index source match:", same_source)
