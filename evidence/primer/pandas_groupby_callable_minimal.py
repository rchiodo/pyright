from __future__ import annotations

from collections.abc import Callable
from typing import Literal

import pandas as pd
from pandas._typing import Scalar
from pandas.core.groupby.generic import DataFrameGroupBy


def scalar(frame: pd.DataFrame) -> pd.DataFrame:
    def consume(factory: Callable[[str], DataFrameGroupBy[Scalar, Literal[False]]]) -> pd.DataFrame:
        return factory("a").size()

    return consume(frame.groupby)


if __name__ == "__main__":
    result = scalar(pd.DataFrame({"a": ["x", "x", "y"], "values": [1, 2, 3]}))
    print(result.columns)
