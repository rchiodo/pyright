from typing import Iterable

from sympy.core.basic import Basic
from sympy.core.containers import Tuple
from sympy.core.symbol import Symbol


def valid_solution(symbols: list[Symbol], sol: Tuple) -> dict[Symbol, Basic]:
    return dict(zip(symbols, sol))


def invalid_solution(symbols: list[Symbol], sol: Basic) -> object:
    return dict(zip(symbols, sol))


def valid_iterables(symbols: Iterable[str], values: Iterable[int]) -> dict[str, int]:
    return dict(zip(symbols, values))


def invalid_triple() -> object:
    return dict([(1, 2, 3)])
