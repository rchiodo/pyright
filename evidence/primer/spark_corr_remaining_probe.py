from typing import Literal, reveal_type

import pandas as pd


Method = Literal["pearson", "spearman", "kendall"]


def use(series: pd.Series, other: pd.Series) -> None:
    for method in ["pearson", "spearman", "kendall"]:
        reveal_type(method)  # loop_type
        reveal_type(series + 1)  # receiver_type
        (series + 1).corr(other, method=method)  # original_shape

    permitted: tuple[Method, ...] = ("pearson", "spearman", "kendall")
    for method in permitted:
        (series + 1).corr(other, method=method)  # typed_control

    (series + 1).corr(other, method="pearson")  # literal_control
    (series + 1).corr(other, method="std")  # invalid_computed
    series.corr(other, method="std")  # invalid_existing_receiver
