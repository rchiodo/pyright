from datetime import date, timedelta
from typing import Any, reveal_type

import numpy as np
import pandas as pd
from pandas._stubs_only import Supports_ProtoFloorDiv


def operands(
    date_series: pd.Series[date],
    other_dates: pd.Series[date],
    delta_series: pd.Series[pd.Timedelta],
    timestamp_series: pd.Series[pd.Timestamp],
    dynamic_series: pd.Series[Any],
) -> None:
    reveal_type(date_series - other_dates)
    reveal_type(date_series - date(2012, 1, 1))
    reveal_type(date(2013, 3, 11) - date_series)
    reveal_type(delta_series // np.timedelta64(1, "s"))
    reveal_type(dynamic_series // np.timedelta64(1, "s"))
    reveal_type(timestamp_series - pd.Timestamp("2012-01-01"))
    reveal_type(date_series - 1)
    reveal_type(date(2013, 3, 11) - date(2012, 1, 1))


def gradual_protocol(
    gradual: pd.Series[Any],
    duration: pd.Series[pd.Timedelta],
    seconds: np.timedelta64[timedelta],
) -> None:
    concretized: pd.Series[pd.Timedelta] = gradual
    valid_protocol: Supports_ProtoFloorDiv[np.timedelta64[timedelta], int] = duration
    gradual_protocol: Supports_ProtoFloorDiv[np.timedelta64[timedelta], int] = gradual
    reveal_type(concretized // seconds)
    reveal_type(duration // seconds)
    reveal_type(gradual // seconds)
    reveal_type(gradual.__floordiv__(seconds))
    reveal_type(gradual._proto_floordiv(seconds))
    reveal_type(gradual_protocol)
    reveal_type(valid_protocol)
