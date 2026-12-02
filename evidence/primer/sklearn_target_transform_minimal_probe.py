import numpy as np
from numpy.typing import NDArray
from sklearn.preprocessing import FunctionTransformer


Array = NDArray[np.float64]


def identity(value: Array) -> Array:
    return value


def wrong(value: Array) -> str:
    return "bad"


def valid(value: Array) -> None:
    transformer = FunctionTransformer(func=identity, validate=True, check_inverse=False)
    result = transformer.transform(value)
    reveal_type(result)
    print(result.ndim)
    print(result.shape[1])
    print(result.squeeze(axis=1))


def invalid(value: Array) -> None:
    transformer = FunctionTransformer(func=wrong, validate=True, check_inverse=False)
    result = transformer.transform(value)
    reveal_type(result)
    print(result.ndim)
