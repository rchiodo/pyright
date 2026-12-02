import sys


sys.path.pop(0)
import asyncio
import json
from pathlib import Path
import socket


here = Path(__file__).resolve().parent
projects = Path(r"Q:\src\primer-cmp\base\projects")
mode = sys.argv[1]
result = {"python": sys.version, "mode": mode}


def describe(entries):
    rows = []
    for family, kind, proto, canonical, address in entries:
        assert family in (socket.AF_INET, socket.AF_INET6)
        assert (family == socket.AF_INET and len(address) == 2) or (
            family == socket.AF_INET6 and len(address) == 4
        )
        try:
            name = kind.name
        except AttributeError as exc:
            name = f"AttributeError: {exc}"
        rows.append({"family": str(family), "kind": int(kind), "kind_type": type(kind).__name__,
                     "kind_name": name, "address": address})
    assert rows
    return rows


if mode == "trio":
    sys.path.insert(0, str(projects / "trio" / "src"))
    import trio
    from trio._tests.test_socket import MonkeypatchedGAI

    async def resolve():
        return {
            host: {
                "stream": describe(await trio.socket.getaddrinfo(host, 27017, type=socket.SOCK_STREAM)),
                "default": describe(await trio.socket.getaddrinfo(host, 27017)),
            }
            for host in ("127.0.0.1", "localhost")
        }

    result["trio"] = trio.run(resolve)
    fixture = MonkeypatchedGAI(socket.getaddrinfo)
    result["original_fixture"] = describe(
        fixture.getaddrinfo("127.0.0.1", 27017, flags=socket.AI_NUMERICHOST)
    )
    assert all(
        any(row["kind_type"] == "int" and row["kind_name"].startswith("AttributeError") for row in values["default"])
        for values in result["trio"].values()
    )
    assert result["original_fixture"][0]["kind_type"] == "int"
elif mode == "mongo":
    sys.path.insert(0, str(projects / "mongo-python-driver"))
    import pymongo
    from pymongo.asynchronous import helpers as asynchronous
    from pymongo.synchronous import helpers as synchronous

    async def resolve():
        return await asynchronous._getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM)

    result["pymongo_version"] = pymongo.version
    result["sync_is_sync"] = synchronous._IS_SYNC
    result["async_is_sync"] = asynchronous._IS_SYNC
    result["sync"] = describe(synchronous._getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM))
    result["async"] = describe(asyncio.run(resolve()))
    first = socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM)
    second = socket.getaddrinfo("127.0.0.1", 27017, type=socket.SOCK_STREAM)
    result["returns_distinct_lists"] = first is not second
    alias = first
    alias.append((socket.AF_INET6, socket.SOCK_STREAM, 0, "", ("127.0.0.1", 27017)))
    try:
        first[-1][4][3]
    except IndexError as exc:
        result["constructed_alias_error"] = f"IndexError: {exc}"
    else:
        raise AssertionError("Expected malformed IPv6 address to fail")
    assert result["sync_is_sync"] and not result["async_is_sync"] and result["returns_distinct_lists"]
elif mode == "pyodide":
    sys.path.insert(0, str(projects / "pyodide" / "src" / "py"))
    from pyodide.webloop import IN_PYODIDE, WebLoop

    class HostLoop(WebLoop):
        def create_future(self):
            return asyncio.get_running_loop().create_future()

    original = socket.getaddrinfo
    calls = []

    def wrapped(*args, **kwargs):
        calls.append((args, kwargs))
        return original(*args, **kwargs)

    async def resolve():
        loop = HostLoop()
        resolved = await loop.getaddrinfo("127.0.0.1", 27017, family=socket.AF_INET, type=socket.SOCK_STREAM)
        try:
            await loop.run_in_executor(None, original)
        except TypeError as exc:
            missing = f"TypeError: {exc}"
        else:
            raise AssertionError("Expected missing-arguments control to fail")
        return describe(resolved), missing

    socket.getaddrinfo = wrapped
    try:
        result["resolved"], result["missing_arguments"] = asyncio.run(resolve())
    finally:
        socket.getaddrinfo = original
    result["forwarded_arg_count"] = len(calls[0][0])
    result["in_pyodide"] = IN_PYODIDE
    assert len(calls) == 1 and result["forwarded_arg_count"] == 6 and not IN_PYODIDE
else:
    raise ValueError(mode)

destination = here / f"socket-{mode}-independent-runtime.json"
destination.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Wrote", destination)
