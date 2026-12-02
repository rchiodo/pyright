from datetime import date, timedelta
from typing import Any, reveal_type

import numpy as np
import pandas as pd


def floor_divide(series: pd.Series[Any], unit: np.timedelta64[timedelta]) -> None:
    typed: pd.Series[pd.Timedelta] = series
    reveal_type(typed // unit)
    reveal_type(series // unit)


def date_subtract(left: pd.Series[Any], right: pd.Series[Any]) -> None:
    dates_left = left.dt.date
    dates_right = right.dt.date
    reveal_type(dates_left)
    dates_left - dates_right
    dates_left - date(2012, 1, 1)
    date(2013, 3, 11) - dates_right
