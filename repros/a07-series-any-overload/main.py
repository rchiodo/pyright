# Inlined mimic of pandas-stubs overloads that dispatch on Series[Never] / Series[Timedelta] / Series[Timestamp].
from datetime import datetime, timedelta
from typing import Any, Generic, Never, TypeVar, assert_type, overload

S = TypeVar("S")


class TimestampProperties: ...
class TimedeltaProperties: ...
class CombinedDatetimelikeProperties(TimestampProperties, TimedeltaProperties): ...


class DtDescriptor:
    @overload
    def __get__(self, instance: "Series[Never]", owner: type["Series[Any]"], /) -> CombinedDatetimelikeProperties: ...
    @overload
    def __get__(self, instance: "Series[datetime]", owner: type["Series[Any]"], /) -> TimestampProperties: ...
    @overload
    def __get__(self, instance: "Series[timedelta]", owner: type["Series[Any]"], /) -> TimedeltaProperties: ...
    def __get__(self, instance: Any, owner: Any, /) -> Any:
        return CombinedDatetimelikeProperties()


class Series(Generic[S]):
    dt = DtDescriptor()

    @overload
    def floordiv(self: "Series[Never]", other: timedelta) -> Never: ...
    @overload
    def floordiv(self: "Series[timedelta]", other: timedelta) -> "Series[int]": ...
    def floordiv(self, other: Any) -> Any:
        return Series()


def frame_column() -> Series[Any]:
    return Series()


def test_floordiv(left: Series[Any]) -> None:
    # pandas-stubs tests/series/test_floordiv.py expects Never here
    assert_type(left.floordiv(timedelta(seconds=1)), Never)


def test_dt(left: Series[Any]) -> None:
    # pandas-stubs tests/series/test_properties.py
    assert_type(left.dt, CombinedDatetimelikeProperties)


if __name__ == "__main__":
    test_floordiv(frame_column())
    test_dt(frame_column())
