from io import StringIO
from pathlib import Path

from pandera.io import pandas_io, polars_io


def pandas_consumers(schema: object, path: Path) -> None:
    default = pandas_io.to_yaml(schema)
    reveal_type(default)
    default.lower()
    stream_result = pandas_io.to_yaml(schema, stream=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = pandas_io.to_yaml(schema, stream=path)
    reveal_type(path_result)
    path_result.lower()


def polars_consumers(schema: object, path: Path) -> None:
    default = polars_io.to_yaml(schema)
    reveal_type(default)
    default.lower()
    stream_result = polars_io.to_yaml(schema, stream=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = polars_io.to_yaml(schema, stream=path)
    reveal_type(path_result)
    path_result.lower()
