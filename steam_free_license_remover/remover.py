"""The removal run, as the browser version does it: from the first licenses page, walk to the
first page with removable licenses, remove them one by one, then start again from the first
page (removed licenses are gone from the list, so a restart continues where it stopped).

Only package ids read from Steam's own RemoveFreeLicense links are ever sent.
"""

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urljoin, urlparse

from . import auth, licenses, session_store

REMOVE_URL = "https://store.steampowered.com/account/removelicense"
REMOVE_HEADERS = {
    "Origin": "https://store.steampowered.com",
    "Referer": licenses.LICENSES_URL,
    "X-Requested-With": "XMLHttpRequest",
}

OK, RATE_LIMIT, SESSION, NETWORK, ERROR = "ok", "rate_limit", "session", "network", "error"
FINISHED, STOPPED, LIMIT = "finished", "stopped", "limit"
STATES = ("idle", "running", "waiting", "stopped", "finished", "error")


@dataclass
class Pacing:
    """Seconds to wait, as in the browser version."""
    after_removal: float = 3
    rate_limit: float = 120
    network: float = 60
    error: float = 15


@dataclass
class Progress:
    """What survives a restart, and what the waybar module will show."""
    state: str = "idle"           # running | waiting | stopped | finished | error
    note: str = ""
    removed: int = 0              # all runs
    run_removed: int = 0          # this run
    rate_limits: int = 0          # this run
    left: int | None = None       # licenses on the account, as Steam last said
    failed: dict = field(default_factory=dict)   # package id (str) -> name, never retried
    started: float | None = None  # this run
    updated: float | None = None


def progress_path():
    return session_store.state_dir() / "progress.json"


def load_progress(path=None):
    """The saved progress, with defaults for anything missing or malformed."""
    try:
        data = json.loads(Path(path or progress_path()).read_text())
    except (OSError, ValueError):
        data = {}
    p = Progress()
    if not isinstance(data, dict):
        return p
    for k in ("removed", "run_removed", "rate_limits"):
        if isinstance(data.get(k), int) and data[k] >= 0:
            setattr(p, k, data[k])
    if data.get("state") in STATES:
        p.state = data["state"]
    if isinstance(data.get("note"), str):
        p.note = data["note"]
    for k in ("started", "updated"):
        if isinstance(data.get(k), (int, float)) and not isinstance(data[k], bool):
            setattr(p, k, float(data[k]))
    if isinstance(data.get("left"), int):
        p.left = data["left"]
    if isinstance(data.get("failed"), dict):
        p.failed = {str(k): str(v) for k, v in data["failed"].items() if str(k).isdigit()}
    return p


def classify(status, text):
    """Map a removelicense answer to ok | rate_limit | session | network | error."""
    if status == 429:
        return RATE_LIMIT
    if status in (401, 403):
        return SESSION
    if status >= 500:
        return NETWORK
    if status != 200:
        return ERROR
    try:
        code = json.loads(text).get("success")
    except (ValueError, AttributeError):
        return ERROR
    return {1: OK, 29: OK, 84: RATE_LIMIT, 21: SESSION}.get(code, ERROR)   # 29: already removed


def remove_one(web, package_id, sessionid):
    try:
        r = web.post(REMOVE_URL, {"sessionid": sessionid, "packageid": str(package_id)},
                     headers=REMOVE_HEADERS)
    except OSError:
        return NETWORK
    return classify(r.status, r.text)


class _Stop(Exception):
    pass


class _Limit(Exception):
    pass


class Runner:
    def __init__(self, web, session, progress, *, save=lambda p: None, login=auth.web_login,
                 stop=lambda: False, sleep=time.sleep, clock=time.time, say=print,
                 limit=None, pacing=Pacing()):
        self.web, self.session, self.p = web, session, progress
        self._save, self._login, self._stop, self._sleep = save, login, stop, sleep
        self._clock, self._say, self.limit, self.pacing = clock, say, limit, pacing
        self.sessionid = None
        self.session_fails = 0

    # -- helpers --------------------------------------------------------------
    def save(self, state=None, note=None):
        if state is not None:
            self.p.state = state
        if note is not None:
            self.p.note = note
        self.p.updated = self._clock()
        self._save(self.p)

    def pause(self, seconds):
        """Sleep in short steps so a stop request is noticed within a second."""
        left = seconds
        while left > 0:
            if self._stop():
                raise _Stop
            step = min(1.0, left)
            self._sleep(step)
            left -= step
        if self._stop():
            raise _Stop

    def relogin(self):
        self.session_fails += 1
        if self.session_fails > 3:
            raise auth.LoginError("Steam keeps rejecting the session; run `login` again")
        self._say("Session expired, renewing the login.")
        self.sessionid = self._login(self.web, self.session)

    # -- the run --------------------------------------------------------------
    def run(self):
        """Returns finished | stopped | limit; raises LoginError or LicensesError on a hard error."""
        self.p.run_removed, self.p.rate_limits, self.p.started = 0, 0, self._clock()
        self.save("running", "Logging in")
        try:
            self.sessionid = self._login(self.web, self.session)
            while True:
                batch = self.next_batch()
                if not batch:
                    self.save("finished", "No removable free licenses are left")
                    return FINISHED
                for lic in batch:
                    self.remove(lic)
        except _Stop:
            self.save("stopped", "Stopped")
            return STOPPED
        except _Limit:
            self.save("stopped", f"Stopped after {self.limit} removals (--limit)")
            return LIMIT
        except (auth.LoginError, licenses.LicensesError) as e:
            self.save("error", e.args[0])
            raise

    def next_batch(self):
        """From the first page, walk to the first page with licenses to remove; [] when none."""
        url, n, bounces, page_fails = licenses.LICENSES_URL, 1, 0, 0
        while True:
            if self._stop():
                raise _Stop
            try:
                final_url, page = licenses.fetch_page(self.web, url)
            except licenses.LoggedOut:
                self.relogin()
                url, n = licenses.LICENSES_URL, 1
                continue
            except (OSError, licenses.LicensesError) as e:
                page_fails += 1
                if page_fails > 5:
                    raise licenses.LicensesError(f"the licenses page keeps failing ({e})") from e
                self.save("waiting", "No connection to Steam; retrying in a minute")
                self.pause(self.pacing.network)
                continue
            page_fails = 0
            if page.rows == 0 and page.total != 0:
                # No license rows, yet Steam doesn't say the account is empty: the page changed.
                # Never report "finished" (which uninstalls) on a page we can't read.
                raise licenses.LicensesError("the licenses page shows no licenses; Steam may have changed it")
            if n > 1 and "offset=" not in urlparse(final_url).query:
                bounces += 1   # Steam sent the walk back to the first page: walk again
                if bounces > 5:
                    raise licenses.LicensesError("Steam keeps rejecting the page links; try again later")
                url, n = licenses.LICENSES_URL, 1
                continue
            if page.total is not None:
                self.p.left = page.total
            batch = [lic for lic in page.removable if str(lic.package_id) not in self.p.failed]
            if batch:
                return batch
            if not page.next_url:
                return []
            url, n = urljoin(final_url, page.next_url), n + 1
            if not licenses.is_licenses_url(url):
                raise licenses.LicensesError(f"unexpected next-page link: {url}")
            if n > licenses.MAX_PAGES:
                raise licenses.LicensesError(f"more than {licenses.MAX_PAGES} pages; stopping")
            self.save("running", f"Looking for removable licenses, page {n}")

    def remove(self, lic):
        label = lic.name or f"package {lic.package_id}"
        tries = 0
        while True:
            if self._stop():
                raise _Stop
            self.save("running", f"Removing {label}")
            result = remove_one(self.web, lic.package_id, self.sessionid)
            if result == OK:
                self.session_fails = 0
                self.p.removed += 1
                self.p.run_removed += 1
                if self.p.left:
                    self.p.left -= 1
                self.save(note=f"Removed {label}")
                self._say(f"removed {lic.package_id}\t{label}")
                if self.limit and self.p.run_removed >= self.limit:
                    raise _Limit
                self.pause(self.pacing.after_removal)
                return
            if result == RATE_LIMIT:
                self.p.rate_limits += 1
                at = time.strftime("%H:%M", time.localtime(self._clock() + self.pacing.rate_limit))
                self.save("waiting", f"Steam rate limit; retrying at {at}")
                self.pause(self.pacing.rate_limit)
            elif result == SESSION:
                self.relogin()
            elif result == NETWORK:
                self.save("waiting", "No connection to Steam; retrying in a minute")
                self.pause(self.pacing.network)
            else:
                tries += 1
                if tries >= 3:
                    self.p.failed[str(lic.package_id)] = lic.name
                    self.save(note=f"Skipped {label} after 3 failed attempts")
                    self._say(f"skipped {lic.package_id}\t{label} (3 failed attempts)")
                    return
                self.pause(self.pacing.error)


def save_progress(progress, path=None):
    session_store.save(asdict(progress), path or progress_path())
