from typing import reveal_type

from sympy import Dummy
from sympy.core.expr import Expr
from sympy.solvers.ode.single import Separable, SeparableReduced


def original_types(base: Separable, reduced: SeparableReduced) -> None:
    reveal_type(base._get_match_object())
    reveal_type(reduced._get_match_object())
    reveal_type(reduced.r2)
    reveal_type(reduced.r2["power"])
    reveal_type(reduced.r2["u"])
    reduced.r2["power"].dummy_index
    reduced.r2["u"].dummy_index


def base_mapping_consumer(base: Separable) -> None:
    m1 = base._get_match_object()[0]
    if isinstance(m1, dict):
        for value in m1.values():
            reveal_type(value)
            value.append(1)


class MinimalMatcher:
    def __init__(self) -> None:
        self.r2 = {"t": Dummy("t")}

    def update(self, power: Expr, u: Expr) -> None:
        self.r2.update({"power": power, "u": u})
        reveal_type(self.r2)
        reveal_type(self.r2["power"])
        self.r2["power"].dummy_index

    def update_unknown(self, power, u) -> None:
        reveal_type(power)
        reveal_type(u)
        reveal_type({"power": power, "u": u})
        self.r2.update({"power": power, "u": u})

    def update_mixed(self, power, u: Expr) -> None:
        reveal_type({"power": power, "u": u})
        self.r2.update({"power": power, "u": u})

    def update_union(self, choice: bool, unknown, known: Expr) -> None:
        value = unknown if choice else known
        reveal_type(value)
        reveal_type({"power": value, "u": value})
        self.r2.update({"power": value, "u": value})
