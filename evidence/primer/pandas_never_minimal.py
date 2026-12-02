from __future__ import annotations

from typing import Any, Never, assert_type

import numpy as np
from numpy.typing import NDArray
import pandas as pd


def consume(s: pd.Series[Any], d: NDArray[np.timedelta64]) -> int:
    if s.empty:
        reveal_type(s.floordiv(d))
    s.floordiv(d)
    return 1 + "wrong"


def operator_assert(s: pd.Series[Any], d: pd.TimedeltaIndex) -> None:
    assert_type(s // d, Never)
