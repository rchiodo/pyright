import asyncio
import json
import socket
import sys
from pathlib import Path


project = Path(r"Q:\src\primer-cmp\base\projects\websockets")
sys.path.insert(0, str(project / "src"))
from websockets.asyncio.server import serve


async def handler(connection):
    pass


async def main():
    async with serve(handler, host="127.0.0.1", port=None) as server:
        assert server.sockets and all(s.getsockname()[1] > 0 for s in server.sockets)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        address = sock.getsockname()
        async with serve(handler, sock=sock) as server:
            assert any(s.getsockname() == address for s in server.sockets)
    try:
        await serve(handler)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected a missing host, port and socket to fail")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        try:
            await serve(handler, host="127.0.0.1", sock=sock)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected conflicting host and socket to fail")
    return {
        "host_without_port_succeeds": True, "preexisting_socket_succeeds": True,
        "missing_all_fails": True, "conflicting_host_and_socket_fails": True,
        "python": sys.version,
    }


print(json.dumps(asyncio.run(main())))
