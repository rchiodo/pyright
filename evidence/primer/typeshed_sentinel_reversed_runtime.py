import copy
import importlib.metadata
import json
from pathlib import Path
import runpy
import sys

import anyio
import typing_extensions
from anyio._core import _typedattr
from anyio import itertools as anyio_itertools


fixture = Path(r"Q:\src\primer-cmp\base\projects\anyio")
typedattr_tests = runpy.run_path(str(fixture / r"tests\test_typedattr.py"))
itertools_tests = runpy.run_path(str(fixture / r"tests\test_itertools.py"))
typedattr_tests["test_typedattr_keyerror"]()
typedattr_tests["test_typedattr_set_subclassing"]()
tee = itertools_tests["TestTee"]()
for name in ("test_iterable", "test_asynciter", "test_n_zero", "test_n_one_creates_peekable_iterator"):
    anyio.run(getattr(tee, name))

marker = typing_extensions.sentinel("marker")
assert marker is copy.copy(marker)
assert repr(marker) == "marker"
assert repr(_typedattr.undefined) == "undefined"
assert repr(anyio_itertools._tee_end) == "_tee_end"
for factory in (lambda: map(str, [1, 2]), lambda: (x for x in [1, 2])):
    try:
        reversed(factory())
    except TypeError as error:
        assert "not reversible" in str(error)
    else:
        raise AssertionError("nonreversible iterator unexpectedly accepted")
assert list(reversed([1, 2])) == [2, 1]


class OwnReverse:
    def __reversed__(self):
        return "backwards"


assert reversed(OwnReverse()) == "backwards"
print(json.dumps({
    "python": sys.version,
    "typing_extensions": importlib.metadata.version("typing_extensions"),
    "original_anyio_typedattr_tests": 2,
    "original_anyio_tee_tests": 4,
    "sentinel_identity_and_reprs": True,
    "reversed_iterator_controls": True,
    "reversed_custom_return": "backwards",
}, indent=2))
