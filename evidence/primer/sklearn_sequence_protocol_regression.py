from __future__ import annotations

import numpy as np
from numpy._core.numeric import _Array1D
from optype.numpy import SequenceND, ToComplexND
from optype.numpy._to import _CanArray, complexfloating_co


def accept(value: ToComplexND) -> None: ...


def reproduce(value: _Array1D[np.int64]) -> None:
    accept((value, ("a", "b")))


def declared(value: SequenceND[complex | _CanArray[complexfloating_co]]) -> None:
    reveal_type(value.__iter__)


def accept_declared(value: SequenceND[complex | _CanArray[complexfloating_co]]) -> None: ...
def accept_narrow(value: SequenceND[_Array1D[np.int64]]) -> None: ...


accept_declared((1j, 2j))
accept_narrow((1j, 2j))
