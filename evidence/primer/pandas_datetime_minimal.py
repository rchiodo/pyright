from __future__ import annotations

from typing import TYPE_CHECKING, assert_type, reveal_type

from pandas import DataFrame, Series, Timedelta, Timestamp

if TYPE_CHECKING:
    from pandas.core.indexes.accessors import TimestampProperties


def year(accessor: TimestampProperties) -> int:
    return int(accessor.year.iloc[0])


def valid_consumer(frame: DataFrame) -> int:
    value = frame["ts"].dt
    reveal_type(value)
    return year(value)


def wrong_column(frame: DataFrame) -> None:
    assert_type(frame["td"].dt.year, Series[int])


if __name__ == "__main__":
    frame = DataFrame({"ts": [Timestamp(2025, 12, 6)], "td": [Timedelta(1, "s")]})
    print("valid", valid_consumer(frame))
    try:
        wrong_column(frame)
    except AttributeError as error:
        print(type(error).__name__, str(error))
    else:
        raise AssertionError("timedelta.year unexpectedly exists")
