from io import StringIO
from pathlib import Path

from pandera.io import ibis_io, pyspark_sql_io


def ibis_yaml_consumers(schema: object, path: Path) -> None:
    default = ibis_io.to_yaml(schema)
    reveal_type(default)
    default.lower()
    stream_result = ibis_io.to_yaml(schema, stream=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = ibis_io.to_yaml(schema, stream=path)
    reveal_type(path_result)
    path_result.lower()


def ibis_json_consumers(schema: object, path: Path) -> None:
    default = ibis_io.to_json(schema)
    reveal_type(default)
    default.lower()
    stream_result = ibis_io.to_json(schema, target=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = ibis_io.to_json(schema, target=path)
    reveal_type(path_result)
    path_result.lower()


def pyspark_yaml_consumers(schema: object, path: Path) -> None:
    default = pyspark_sql_io.to_yaml(schema)
    reveal_type(default)
    default.lower()
    stream_result = pyspark_sql_io.to_yaml(schema, stream=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = pyspark_sql_io.to_yaml(schema, stream=path)
    reveal_type(path_result)
    path_result.lower()


def pyspark_json_consumers(schema: object, path: Path) -> None:
    default = pyspark_sql_io.to_json(schema)
    reveal_type(default)
    default.lower()
    stream_result = pyspark_sql_io.to_json(schema, target=StringIO())
    reveal_type(stream_result)
    stream_result.lower()
    path_result = pyspark_sql_io.to_json(schema, target=path)
    reveal_type(path_result)
    path_result.lower()
