import pandas as pd
from pyspark.sql import Row


def accepts_timestamp(expiry: int) -> None:
    pass


def where_case(pdf: pd.DataFrame) -> None:
    reveal_type(pdf.a)
    reveal_type(pdf.a + 10)
    pdf.where(pdf > 2, pdf.a + 10, axis=0)
    pdf.where(pdf > 2, 10, axis=0); pdf.where(pdf > 2, 10, axis="nonsense")


def timer_case(row: Row | pd.DataFrame) -> None:
    event_time_ms = row.event_time_ms
    reveal_type(event_time_ms)
    reveal_type(event_time_ms + 5000)
    accepts_timestamp(event_time_ms + 5000)


def row_case(row: Row) -> None:
    accepts_timestamp(row.event_time_ms + 5000)


def pandas_case(row: pd.DataFrame) -> None:
    accepts_timestamp(row.event_time_ms + 5000)
