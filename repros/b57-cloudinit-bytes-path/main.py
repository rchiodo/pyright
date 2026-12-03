import os
import tempfile
from pathlib import Path
from typing import reveal_type


class Reader:
    def __init__(self, base_path):
        self.base_path = base_path
        self._versions = None

    def _path_join(self, base, *parts):
        return os.path.join(base, *parts)

    def versions(self):
        if self._versions is None:
            path = self._path_join(self.base_path, "openstack")
            self._versions = sorted(os.listdir(path))
        return self._versions


class BytesReader(Reader):
    def _path_join(self, base: str, *parts: str) -> bytes:
        return os.path.join(base, *parts).encode()


def consume(base: str) -> str:
    versions = BytesReader(base).versions()
    reveal_type(versions)
    name: str = versions[0]
    return name.casefold()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "openstack"
        path.mkdir()
        (path / "version").mkdir()
        try:
            consume(directory)
        except AttributeError as error:
            print(type(error).__name__, str(error))
        else:
            raise AssertionError("bytes unexpectedly supports casefold")
