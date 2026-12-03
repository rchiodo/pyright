# Mirrors scikit-learn: sklearn/utils/validation.py validate_data,
# sklearn/preprocessing/_function_transformer.py FunctionTransformer, and
# sklearn/compose/_target.py TransformedTargetRegressor.fit (lines 281-283).


class Array:
    ndim: int = 2
    shape: tuple[int, int] = (1, 1)

    def squeeze(self, axis: int) -> "Array":
        return self


def check_array(X, **params) -> Array:
    return Array()


def validate_data(_estimator, /, X="no_validation", y="no_validation", reset=True, skip_check_array=False):
    no_val_X = isinstance(X, str) and X == "no_validation"
    no_val_y = y is None or (isinstance(y, str) and y == "no_validation")
    if no_val_X and no_val_y:
        raise ValueError("Validation should be done on X, y or both.")
    if skip_check_array:
        if not no_val_X and no_val_y:
            out = X
        elif no_val_X and not no_val_y:
            out = y
        else:
            out = X, y
    elif not no_val_X and no_val_y:
        out = check_array(X)
    elif no_val_X and not no_val_y:
        out = check_array(y)
    else:
        out = check_array(X), check_array(y)
    return out


def _identity(X):
    return X


class FunctionTransformer:
    def __init__(self, func=None, validate=False):
        self.func = func
        self.validate = validate

    def transform(self, X):
        if self.validate:
            X = validate_data(self, X, reset=False)
        out = self._transform(X, func=self.func)
        return out

    def _transform(self, X, func=None):
        if func is None:
            func = _identity
        return func(X)


class TransformedTargetRegressor:
    def __init__(self, func=None):
        self.func = func

    def fit(self, X, y):
        self.transformer_ = FunctionTransformer(func=self.func, validate=True)
        y_trans = self.transformer_.transform(y)
        reveal_type(y_trans)
        if y_trans.ndim == 2 and y_trans.shape[1] == 1:
            y_trans = y_trans.squeeze(axis=1)
        return self
