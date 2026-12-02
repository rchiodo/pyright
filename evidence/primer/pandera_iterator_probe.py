from collections.abc import Iterable
from typing import Any

import pandas as pd
from pandas._typing import SequenceNotStr


def rows(values: Iterable[SequenceNotStr[Any]]) -> None:
    pass


def check(frame: pd.DataFrame, valid: Iterable[SequenceNotStr[Any]]) -> None:
    reveal_type(frame.__iter__)
    rows(frame)
    rows(valid)
    pd.DataFrame.from_records(data=frame)
    pd.DataFrame.from_records(data=[[1, 2], [3, 4]])
