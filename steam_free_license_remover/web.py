"""A tiny HTTP client with cookies, on the standard library only."""

from dataclasses import dataclass, field
from http.cookiejar import Cookie, CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"


@dataclass
class Response:
    status: int
    url: str
    text: str
    headers: dict = field(default_factory=dict)


class Web:
    def __init__(self):
        self.jar = CookieJar()
        self._opener = build_opener(HTTPCookieProcessor(self.jar))

    def request(self, url, data=None, headers=None, timeout=60):
        body = urlencode(data).encode() if data is not None else None
        req = Request(url, data=body, headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            with self._opener.open(req, timeout=timeout) as r:
                return Response(r.status, r.url, r.read().decode("utf-8", "replace"), dict(r.headers))
        except HTTPError as e:
            return Response(e.code, url, e.read().decode("utf-8", "replace"), dict(e.headers))

    def get(self, url, **kw):
        return self.request(url, **kw)

    def post(self, url, data, **kw):
        return self.request(url, data=data, **kw)

    def set_cookie(self, domain, name, value):
        self.jar.set_cookie(Cookie(
            0, name, value, None, False, domain, False, False, "/", True, True,
            None, False, None, None, {},
        ))

    def cookie(self, domain, name):
        for c in self.jar:
            if c.domain == domain and c.name == name:
                return c.value
        return None
