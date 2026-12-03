# Mimics numpy 2.1.3's ndarray.__getitem__, whose third overload spells the
# Ellipsis type with the bare builtin name `ellipsis` (no import).
from typing import Any, Generic, SupportsIndex, TypeVar, overload

_DType_co = TypeVar("_DType_co", covariant=True)

class ndarray(Generic[_DType_co]):
    @overload
    def __getitem__(self, key: SupportsIndex) -> Any: ...
    @overload
    def __getitem__(self, key: None | slice | ellipsis | SupportsIndex) -> ndarray[_DType_co]: ...
