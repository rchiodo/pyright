import socket
from typing import Literal, TypeAlias, reveal_type


WideEntry: TypeAlias = tuple[
    socket.AddressFamily,
    socket.SocketKind,
    int,
    str,
    tuple[str, int] | tuple[str, int, int, int] | tuple[int, bytes],
]
NarrowEntry: TypeAlias = (
    tuple[Literal[socket.AddressFamily.AF_INET], socket.SocketKind, int, str, tuple[str, int]]
    | tuple[
        Literal[socket.AddressFamily.AF_INET6],
        socket.SocketKind,
        int,
        str,
        tuple[str, int, int, int] | tuple[int, bytes],
    ]
)


def original_mongo_shape() -> list[WideEntry]:
    return socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM)


def original_trio_shape() -> list[NarrowEntry]:
    return socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM)


def copy_before_widening() -> list[WideEntry]:
    return list(socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM))


def invalid_mutable_alias(entries: list[NarrowEntry]) -> list[WideEntry]:
    return entries


def invalid_ipv6_shape() -> list[NarrowEntry]:
    return [(socket.AF_INET6, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 27017))]


def check_ipv4_correlation() -> None:
    for entry in socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM):
        if entry[0] == socket.AF_INET:
            reveal_type(entry[4])
            host: str = entry[4][0]
            print(host)
