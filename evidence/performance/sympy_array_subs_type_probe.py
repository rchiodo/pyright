from typing import reveal_type

from sympy import Indexed, symbols
from sympy.tensor.array.dense_ndim_array import ImmutableDenseNDimArray
from sympy.tensor.array.sparse_ndim_array import ImmutableSparseNDimArray


x, y, z, w = symbols("x y z w")
i, j = symbols("i j")
dense = ImmutableDenseNDimArray([[x, y], [z, w]])
sparse = ImmutableSparseNDimArray([1, 2, 3])
value = dense[i, j]
reveal_type(value)
value.subs({i: 0, j: 1})
value.definitely_missing_member()
if isinstance(value, Indexed):
    reveal_type(value)
    value.definitely_missing_member()
sparse_value = sparse[i]
reveal_type(sparse_value)
sparse_value.subs(i, 1)
sparse_value.definitely_missing_member()
