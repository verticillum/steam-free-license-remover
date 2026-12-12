import json

from steam_free_license_remover.web import Response


class FakeWeb:
    """Answers requests from a list of (method, url prefix, handler) routes, in order of use."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []
        self.cookies = {}

    def request(self, url, data=None, headers=None, timeout=60):
        method = "POST" if data is not None else "GET"
        self.calls.append((method, url, data))
        for m, prefix, handler in self.routes:
            if m == method and url.startswith(prefix):
                return handler(url, data)
        raise AssertionError(f"unexpected {method} {url}")

    def get(self, url, **kw):
        return self.request(url, **kw)

    def post(self, url, data, **kw):
        return self.request(url, data=data, **kw)

    def set_cookie(self, domain, name, value):
        self.cookies[(domain, name)] = value

    def cookie(self, domain, name):
        return self.cookies.get((domain, name))


def api(body, eresult=1, status=200):
    return Response(status, "", json.dumps({"response": body}), {"X-eresult": str(eresult)})
