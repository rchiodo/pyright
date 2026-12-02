from typing import reveal_type

from sympy.tensor.tensor import TensMul, TensorHead, TensorIndexType, tensor_indices


def canonicalized_value(value: TensMul) -> None:
    canonical = value.canon_bp()
    reveal_type(canonical)
    canonical[0]
    canonical.data


def tensor_data(value: TensMul) -> None:
    data = value.data
    reveal_type(data)
    2 * data
    -data


space = TensorIndexType("T", dim=2)
i, j = tensor_indices("i,j", space)
a = TensorHead("a", [space])
b = TensorHead("b", [space])
canonical = (a(i) * b(j)).canon_bp()
reveal_type(canonical)
canonical[0]
canonical.data
