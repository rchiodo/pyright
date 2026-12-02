from __future__ import annotations

from typing import Any, assert_type, reveal_type

import numpy as np
import pandas as pd


def consume(frame: pd.DataFrame) -> bytes:
    value = frame["col"].unique()
    reveal_type(value)
    assert_type(value, np.ndarray[tuple[int], np.dtype[Any]])
    return value.tobytes()


def is_array(frame: pd.DataFrame) -> bool:
    return isinstance(frame["col"].unique(), np.ndarray)


if __name__ == "__main__":
    numeric = pd.DataFrame({"col": [1, 2]})
    timestamps = pd.DataFrame({"col": [pd.Timestamp("2025-12-06")]})
    assert consume(numeric)
    assert not is_array(timestamps)
    try:
        consume(timestamps)
    except AttributeError as error:
        print(type(error).__name__, str(error))
    else:
        raise AssertionError("DatetimeArray unexpectedly supports tobytes")
