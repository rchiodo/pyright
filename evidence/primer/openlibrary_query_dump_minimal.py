import datetime as dt
import gzip
import itertools
import sys
from typing import Any


class Text(str):
    pass


class Reference(str):
    pass


def unmarshal(d):
    if isinstance(d, list):
        return [unmarshal(v) for v in d]
    elif isinstance(d, dict):
        if "key" in d and len(d) == 1:
            return Reference(d["key"])
        elif "value" in d and "type" in d:
            if d["type"] == "/type/text":
                return Text(d["value"])
            elif d["type"] == "/type/datetime":
                return dt.datetime.fromisoformat(d["value"])
            else:
                return d["value"]
        else:
            return {k: unmarshal(v) for k, v in d.items()}
    else:
        return d


def marshal(data):
    if isinstance(data, list):
        return [marshal(d) for d in data]
    elif isinstance(data, dict):
        return {k: marshal(v) for k, v in data.items()}
    elif isinstance(data, dt.datetime):
        return {"type": "/type/datetime", "value": data.isoformat()}
    elif isinstance(data, Text):
        return {"type": "/type/text", "value": str(data)}
    elif isinstance(data, Reference):
        return {"key": str(data)}
    else:
        return data


class Response:
    def json(self) -> Any:
        return []


class OpenLibrary:
    def _request(self, query):
        return Response()

    def query(self, q=None, **kw):
        q = dict(q or {})
        q.update(kw)
        q = marshal(q)

        def unlimited_query(q):
            q["limit"] = 1000
            q.setdefault("offset", 0)
            q.setdefault("sort", "key")

            while True:
                result = self.query(q)
                yield from result
                if len(result) < 1000:
                    break
                q["offset"] += len(result)

        if "limit" in q and q["limit"] is False:
            return unlimited_query(q)
        else:
            response = self._request(q)
            return unmarshal(response.json())


def xopen(path: str, mode: str):
    if path.endswith(".gz"):
        return gzip.open(path, mode)
    return open(path, mode)


def read_tsv(file):
    if isinstance(file, str):
        file = xopen(file, "rt")
    for line in file:
        yield line.split("\t")


def generate_dump(cdump_file=None):
    def process(data):
        revision = lambda cols: int(cols[2])
        for key, rows in itertools.groupby(data, key=lambda cols: cols[1]):
            row = max(rows, key=revision)
            yield row

    tjoin = "\t".join
    data = read_tsv(cdump_file or sys.stdin)
    sys.stdout.writelines(tjoin(row) for row in process(data))
