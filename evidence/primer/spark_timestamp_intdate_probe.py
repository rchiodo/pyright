import datetime
from typing import Any

from pyspark.sql.streaming.state import GroupState


class IntDate(int):
    def __getattribute__(self, name: str) -> Any:
        if name == "__class__":
            return datetime.datetime
        if name == "tzinfo":
            return datetime.timezone.utc
        if name == "utctimetuple":
            return datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc).utctimetuple
        if name == "microsecond":
            return 123456
        return super().__getattribute__(name)


def consume(group: GroupState) -> int:
    timestamp: int = IntDate(123)
    group.setTimeoutTimestamp(timestamp)
    return group._timeout_timestamp.bit_length()


def ordinary(group: GroupState) -> int:
    group.setTimeoutTimestamp(1000)
    return group._timeout_timestamp.bit_length()


def invalid(group: GroupState) -> None:
    group.setTimeoutTimestamp("invalid")
