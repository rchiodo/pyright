from collections.abc import Callable
from pymysql.connections import Connection


def sanitize(connection: Connection) -> str:
    escape: Callable[..., str] = getattr(connection, "_escape_string", None) or connection.escape_string
    return escape("test")


def public_escape(connection: Connection) -> str:
    return connection.escape_string("test")


def invalid_attribute(connection: Connection) -> None:
    connection.definitely_not_an_escape_method
