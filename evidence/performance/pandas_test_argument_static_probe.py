import numpy as np
import pandas as pd
from pandas.core.arrays.datetimes import DatetimeArray


def probe(index: pd.DatetimeIndex, array: DatetimeArray, timestamp: pd.Timestamp) -> None:
    index.searchsorted(timestamp)
    array.searchsorted(timestamp)
    np.random.default_rng(2).choice([1, 2, None], 30)
