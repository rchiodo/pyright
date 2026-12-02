from typing import Any
import numpy as np
from xarray.core.indexing import ExplicitIndexer


def any_arm(a: np.ndarray[Any, Any], k: ExplicitIndexer):
    return a[k]


def unknown_generic_arm(a: np.ndarray[Any, np.dtype[np.generic[Any]]], k: ExplicitIndexer):
    return a[k]


def both(a: np.ndarray[Any, Any] | np.ndarray[Any, np.dtype[np.generic[Any]]], k: ExplicitIndexer):
    return a[k]
