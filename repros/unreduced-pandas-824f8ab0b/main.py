from fakenp import ndarray


def direct(a: ndarray[int], label: object):
    reveal_type(a[label])


class Series:
    _values: ndarray

    # Return type is inferred, like pandas.Series._get_value.
    def _get_value(self, label: object):
        return self._values[label]


def value_counts(s: Series, label: object):
    result = s._get_value(label)
    reveal_type(result)
    result.index
