import json
import tempfile
import unittest
from pathlib import Path

from steam_free_license_remover import auth, licenses, remover
from steam_free_license_remover.web import Response
from tests.fakes import FakeWeb
from tests.test_licenses import page, row

URL = licenses.LICENSES_URL


def answer(code, status=200):
    return Response(status, "", json.dumps({"success": code}))


class Steam:
    """A fake account: a list of (package id or None for a paid license, name) and
    removelicense answers queued per package id (default: success)."""

    def __init__(self, licenses_, per_page=2, answers=None):
        self.licenses = list(licenses_)
        self.per_page = per_page
        self.answers = {k: list(v) for k, v in (answers or {}).items()}
        self.removed = []
        self.web = FakeWeb([
            ("POST", remover.REMOVE_URL, self.remove),
            ("GET", URL, self.page),
        ])

    def page(self, url, data):
        offset = int(url.split("offset=")[1].split("&")[0]) if "offset=" in url else 0
        rows = [row("d", name, "Complimentary" if pid else "Steam Store", pid)
                for pid, name in self.licenses[offset:offset + self.per_page]]
        more = offset + self.per_page < len(self.licenses)
        return Response(200, url, page(rows, len(self.licenses),
                                       f"?offset={offset + self.per_page}&amp;cursor=c" if more else None))

    def remove(self, url, data):
        pid = int(data["packageid"])
        assert data["sessionid"] == "SID", data
        queued = self.answers.get(pid)
        r = queued.pop(0) if queued else answer(1)
        if json.loads(r.text or "{}").get("success") == 1:
            self.licenses = [(p, n) for p, n in self.licenses if p != pid]
            self.removed.append(pid)
        return r


def runner(steam, **kw):
    slept = []
    saved = []
    logins = []

    def login(web, session):
        logins.append(1)
        return "SID"

    r = remover.Runner(steam.web, {"steamid": "1", "refresh_token": "t"}, remover.Progress(),
                       save=lambda p: saved.append((p.state, p.note)), login=login,
                       sleep=slept.append, clock=lambda: 0, say=lambda m: None, **kw)
    r.slept, r.saved, r.logins = slept, saved, logins
    return r


class ClassifyTest(unittest.TestCase):
    def test_codes(self):
        cases = {(200, '{"success": 1}'): "ok", (200, '{"success": 29}'): "ok",
                 (200, '{"success": 84}'): "rate_limit", (200, '{"success": 21}'): "session",
                 (200, '{"success": 2}'): "error", (200, "<html>"): "error", (200, "[]"): "error",
                 (429, ""): "rate_limit", (403, ""): "session", (401, ""): "session",
                 (502, ""): "network", (404, ""): "error"}
        for (status, text), want in cases.items():
            self.assertEqual(remover.classify(status, text), want, (status, text))


class RunTest(unittest.TestCase):
    def test_removes_only_licenses_with_a_remove_link_across_pages(self):
        steam = Steam([(None, "Paid"), (None, "Gift"), (1, "A"), (None, "Paid 2"), (2, "B"), (3, "C")])
        r = runner(steam)
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual(steam.removed, [1, 2, 3])
        self.assertEqual([p for p, _ in steam.licenses], [None, None, None])
        self.assertEqual((r.p.removed, r.p.run_removed, r.p.left, r.p.state), (3, 3, 3, "finished"))
        posted = {d["packageid"] for m, u, d in steam.web.calls if m == "POST"}
        self.assertEqual(posted, {"1", "2", "3"})

    def test_rate_limit_waits_and_retries_the_same_license(self):
        steam = Steam([(1, "A")], answers={1: [answer(84), answer(84), answer(1)]})
        r = runner(steam, pacing=remover.Pacing(after_removal=3, rate_limit=120))
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual(steam.removed, [1])
        self.assertEqual(r.p.rate_limits, 2)
        self.assertEqual(sum(r.slept), 2 * 120 + 3)
        self.assertIn(("waiting", "Steam rate limit; retrying at " + remover.time.strftime(
            "%H:%M", remover.time.localtime(120))), r.saved)

    def test_session_expired_renews_login_then_gives_up_after_3(self):
        steam = Steam([(1, "A")], answers={1: [answer(21), answer(1)]})
        r = runner(steam)
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual(len(r.logins), 2)

        steam = Steam([(1, "A")], answers={1: [answer(21)] * 10})
        r = runner(steam)
        with self.assertRaisesRegex(auth.LoginError, "login"):
            r.run()
        self.assertEqual(len(r.logins), 4)
        self.assertEqual(r.p.state, "error")

    def test_skips_after_3_errors_and_remembers_it(self):
        steam = Steam([(1, "Bad"), (2, "B")], answers={1: [answer(2)] * 3})
        r = runner(steam)
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual(steam.removed, [2])
        self.assertEqual(r.p.failed, {"1": "Bad"})
        self.assertEqual(sum(1 for m, u, d in steam.web.calls if m == "POST" and d["packageid"] == "1"), 3)

    def test_network_error_waits_and_retries(self):
        steam = Steam([(1, "A")])
        calls = []
        real = steam.remove

        def flaky(url, data):
            calls.append(1)
            if len(calls) == 1:
                raise OSError("down")
            return real(url, data)
        steam.web.routes[0] = ("POST", remover.REMOVE_URL, flaky)
        r = runner(steam, pacing=remover.Pacing(network=60, after_removal=0))
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual((steam.removed, sum(r.slept)), ([1], 60))

    def test_limit_stops_after_n_removals(self):
        steam = Steam([(1, "A"), (2, "B"), (3, "C")])
        r = runner(steam, limit=2)
        self.assertEqual(r.run(), remover.LIMIT)
        self.assertEqual((steam.removed, r.p.state), ([1, 2], "stopped"))

    def test_stop_during_a_wait_stops_without_another_request(self):
        steam = Steam([(1, "A"), (2, "B")], answers={1: [answer(84)]})
        r = runner(steam)
        r._stop = lambda: len(r.slept) >= 5
        self.assertEqual(r.run(), remover.STOPPED)
        self.assertEqual(steam.removed, [])
        self.assertEqual(r.p.state, "stopped")

    def test_logged_out_page_renews_login(self):
        steam = Steam([(1, "A")])
        first = []

        def page(url, data):
            if not first:
                first.append(1)
                return Response(200, "https://store.steampowered.com/login/", "")
            return steam.page(url, data)
        steam.web.routes[1] = ("GET", URL, page)
        r = runner(steam)
        self.assertEqual(r.run(), remover.FINISHED)
        self.assertEqual((steam.removed, len(r.logins)), ([1], 2))

    def test_unreadable_page_is_an_error_not_finished(self):
        steam = Steam([(1, "A")])
        steam.web.routes[1] = ("GET", URL, lambda url, data: Response(200, url, "<html>new layout</html>"))
        r = runner(steam)
        with self.assertRaisesRegex(licenses.LicensesError, "no licenses"):
            r.run()
        self.assertEqual((steam.removed, r.p.state), ([], "error"))


class ProgressTest(unittest.TestCase):
    def test_round_trip_and_bad_values(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "progress.json"
            self.assertEqual(remover.load_progress(path), remover.Progress())
            remover.save_progress(remover.Progress(removed=5, left=9, failed={"7": "X"}), path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            p = remover.load_progress(path)
            self.assertEqual((p.removed, p.left, p.failed, p.state), (5, 9, {"7": "X"}, "idle"))
            path.write_text('{"removed": -1, "failed": {"x": 1, "8": "Y"}, "left": "no"}')
            p = remover.load_progress(path)
            self.assertEqual((p.removed, p.failed, p.left), (0, {"8": "Y"}, None))


if __name__ == "__main__":
    unittest.main()
