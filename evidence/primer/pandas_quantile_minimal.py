from __future__ import annotations

from typing import assert_type, reveal_type

import numpy as np
import pandas as pd


def ratio(frame: pd.DataFrame) -> tuple[int, int]:
    result = frame[0].quantile(interpolation="nearest")
    reveal_type(result)
    assert_type(result, np.floating)
    return result.as_integer_ratio()


def is_floating(frame: pd.DataFrame) -> bool:
    return isinstance(frame[0].quantile(interpolation="nearest"), np.floating)


if __name__ == "__main__":
    floats = pd.DataFrame({0: [1.0, 2.0, 3.0, 10.0]})
    integers = pd.DataFrame({0: [1, 2, 3, 10]})
    assert ratio(floats) == (3, 1)
    assert not is_floating(integers)
    try:
        ratio(integers)
    except AttributeError as error:
        print(type(error).__name__, str(error))
    else:
        raise AssertionError("integer quantile unexpectedly supports as_integer_ratio")
