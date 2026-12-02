from typing import Any

import numpy as np
from _typeshed import Incomplete
from scipy.sparse import csc_array


def dense(mask: np.ndarray[Any, np.dtype[Incomplete]]) -> None:
    reveal_type(np.any(mask))
    reveal_type(np.flatnonzero(mask))


def sparse(mask: csc_array[np.bool_]) -> None:
    np.any(mask)
    np.flatnonzero(mask)
