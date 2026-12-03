from typing import Any, Generic, TypeVar, overload

T = TypeVar("T")


class float64: ...


class NDArray(Generic[T]):
    shape: tuple[int, ...]


@overload
def asarray(a: NDArray[T]) -> NDArray[T]: ...
@overload
def asarray(a: Any) -> NDArray[Any]: ...
def asarray(a: Any) -> Any: ...


def linspace(start: float, stop: float, num: int) -> NDArray[float64]: ...


def unique(a: NDArray[T]) -> NDArray[T]: ...


# Mirrors sklearn/model_selection/_validation.py:2098 (unannotated helper).
def _translate_train_sizes(train_sizes, n_max_training_samples):
    train_sizes_abs = asarray(train_sizes)
    train_sizes_abs = unique(train_sizes_abs)
    return train_sizes_abs


# Mirrors learning_curve (_validation.py:1765): the default train_sizes is
# np.linspace(...), so the unannotated parameter's inferred type is NDArray[float64].
def learning_curve(estimator, X, y, *, groups=None, train_sizes=linspace(0.1, 1.0, 5), cv=None, scoring=None, n_jobs=None, verbose=0, return_times=False):
    n_max_training_samples = len(X)
    train_sizes_abs = _translate_train_sizes(train_sizes, n_max_training_samples)
    out = [estimator, estimator]
    # Padding that stands in for learning_curve's long body: it pushes the
    # function's code-flow complexity past the limit for call-site return
    # inference, so callers use its general inferred return type.
    for i0 in range(verbose):
        if i0 and n_jobs:
            out = [out[1], out[0]]
    for i1 in range(verbose):
        if i1 and n_jobs:
            out = [out[1], out[0]]
    for i2 in range(verbose):
        if i2 and n_jobs:
            out = [out[1], out[0]]
    for i3 in range(verbose):
        if i3 and n_jobs:
            out = [out[1], out[0]]
    for i4 in range(verbose):
        if i4 and n_jobs:
            out = [out[1], out[0]]
    for i5 in range(verbose):
        if i5 and n_jobs:
            out = [out[1], out[0]]
    for i6 in range(verbose):
        if i6 and n_jobs:
            out = [out[1], out[0]]
    for i7 in range(verbose):
        if i7 and n_jobs:
            out = [out[1], out[0]]
    for i8 in range(verbose):
        if i8 and n_jobs:
            out = [out[1], out[0]]
    for i9 in range(verbose):
        if i9 and n_jobs:
            out = [out[1], out[0]]
    for i10 in range(verbose):
        if i10 and n_jobs:
            out = [out[1], out[0]]
    for i11 in range(verbose):
        if i11 and n_jobs:
            out = [out[1], out[0]]
    if return_times:
        ret = train_sizes_abs, out[0], out[1], out[0], out[1]
    else:
        ret = train_sizes_abs, out[0], out[1]
    return ret


# Mirrors test_validation.py/test_plot.py: unpacking 3 values from a 3-or-5 tuple.
def test(estimator, X, y, train_sizes):
    reveal_type(learning_curve(estimator, X, y, train_sizes=train_sizes))
    a, b, c = learning_curve(estimator, X, y, train_sizes=train_sizes)
