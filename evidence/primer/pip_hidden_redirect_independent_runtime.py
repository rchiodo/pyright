import json
import sys
from pathlib import Path
from urllib.parse import urlparse


project = Path(r"Q:\src\primer-cmp\base\projects\pip")
sys.path = [p for p in sys.path if Path(p).resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(project / "src"))
from pip._internal.utils.misc import HiddenText
from pip._vendor.requests import Request, Response, Session


class Child(HiddenText):
    pass


a, b = HiddenText("secret", "a"), HiddenText("secret", "b")
assert a == b and a != HiddenText("different", "a")
assert a.__eq__("secret") is NotImplemented
assert a.__eq__(Child("secret", "a")) is NotImplemented
assert Child("secret", "a") == Child("secret", "b")


def redirect(url, location):
    request = Request("GET", url).prepare()
    response = Response()
    response.status_code = 302
    response.url = "https://example.invalid/start"
    response.headers["Location"] = location
    response.request = request
    response._content, response._content_consumed = b"", True
    session = Session()
    session.trust_env = False
    next_request = next(session.resolve_redirects(response, request, yield_requests=True))
    return request.url, next_request.url


for url in ("https://example.invalid/start#prior", b"https://example.invalid/start#prior"):
    start, target = redirect(url, "/next")
    assert start == "https://example.invalid/start#prior" and type(start) is str
    assert target == "https://example.invalid/next#prior"
assert redirect("https://example.invalid/start#prior", "/next#new")[1] == "https://example.invalid/next#new"
assert not urlparse(None).fragment
try:
    urlparse("https://example.invalid")._replace(fragment=b"bad").geturl()
except TypeError:
    pass
else:
    raise AssertionError("Expected mixed URL bytes to fail")

print(json.dumps({
    "hidden_text_equality_and_subclasses": True,
    "actual_redirects_for_string_and_bytes_inputs": True,
    "new_fragment_overrides_old": True,
    "none_fragment_is_falsy": True,
    "actual_nonempty_mixed_fragment_raises": True,
    "python": sys.version,
}))
