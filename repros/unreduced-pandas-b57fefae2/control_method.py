# Control: same shape with plain methods instead of properties; flips identically.
class ndarray: ...
class ExtensionArray: ...
class DatetimeArray(ExtensionArray): ...
class TimedeltaArray(ExtensionArray): ...
class PeriodArray(ExtensionArray): ...
class Categorical(ExtensionArray):
    codes: ndarray
class BaseMaskedArray(ExtensionArray):
    _data: ndarray


class IndexOpsMixin:
    def _values(self) -> ExtensionArray | ndarray: ...


class Index(IndexOpsMixin): ...


class Series(IndexOpsMixin):
    name: str


class DataFrame:
    def _values(self) -> ndarray | DatetimeArray | TimedeltaArray | PeriodArray: ...

    def _get_column_array(self, i: int) -> ExtensionArray | ndarray: ...


def get_array(obj, col=None):
    if isinstance(obj, Index):
        arr = obj._values()
    elif isinstance(obj, Series) and (col is None or obj.name == col):
        arr = obj._values()
    else:
        assert col is not None
        arr = obj._get_column_array(0)
    if isinstance(arr, BaseMaskedArray):
        return arr._data
    elif isinstance(arr, Categorical):
        return arr
    return getattr(arr, "_ndarray", arr)


def test(df: DataFrame):
    arr = get_array(df, "a")
    reveal_type(arr)
    arr.codes
