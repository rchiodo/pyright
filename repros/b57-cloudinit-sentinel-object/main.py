# pyright: reportAttributeAccessIssue=false, reportOptionalMemberAccess=true
from typing import reveal_type


class BaseClient:
    def request(self, key):
        return "value" if key == "found" else None

    def get(self, key, default=None, strip=False):
        value = self.request(key)
        if value is None:
            return default
        if value and strip:
            value = value.strip()
        return value


class Client(BaseClient):
    def _get(self, key, default=None, strip=False):
        return super(Client, self).get(key, default=default, strip=strip)

    def get(self, key, default=None, strip=False, encoded=False):
        sentinel = object()
        value = self._get(key, default=sentinel, strip=False)
        if value is sentinel:
            return default
        reveal_type(value)
        if encoded:
            value = value.encode()
        if strip:
            value = value.strip()
        return value


class NoneClient(Client):
    def _get(self, key: str, default: object = None, strip: bool = False) -> None:
        return None


if __name__ == "__main__":
    for encoded, strip in ((True, False), (False, True)):
        try:
            NoneClient().get("found", encoded=encoded, strip=strip)
        except AttributeError as error:
            print(type(error).__name__, str(error))
        else:
            raise AssertionError("None unexpectedly supports the operation")
