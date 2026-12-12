"""Read the account's licenses page and find the removable free licenses.

A license is a candidate only when its row has Steam's own "Remove" link
(javascript:RemoveFreeLicense). Purchases and gifts never have one.
"""

import base64
import binascii
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

LICENSES_URL = "https://store.steampowered.com/account/licenses/"
REMOVE_RE = re.compile(r"^javascript:\s*RemoveFreeLicense\(\s*(\d+)\s*(?:,\s*'([^']*)')?")
TOTAL_RE = re.compile(r"Showing licenses\D*?[\d.,]+\D+?[\d.,]+\D+?([\d.,]+)", re.I)
MAX_PAGES = 2000


class LicensesError(Exception):
    pass


class LoggedOut(LicensesError):
    """Steam sent the licenses page to its login page: the web session is gone."""


@dataclass
class License:
    package_id: int
    name: str
    date: str = ""
    acquisition: str = ""


@dataclass
class Page:
    removable: list = field(default_factory=list)
    rows: int = 0
    total: int | None = None
    next_url: str | None = None


def _decode_name(b64):
    try:
        return base64.b64decode(b64, validate=True).decode("utf-8").strip()
    except (binascii.Error, UnicodeDecodeError):
        return ""


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.page = Page()
        self.text = []
        self._row = None      # list of cell texts in the current <tr>
        self._cell = None     # text parts of the current <td>
        self._remove = None   # (id, b64 name, cell index) of the row's Remove link
        self._in_remove_link = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "tr":
            self._row, self._remove = [], None
        elif tag == "td" and self._row is not None:
            self._cell = []
        elif tag == "a":
            href = (a.get("href") or "").strip()
            m = REMOVE_RE.match(href)
            if m and self._cell is not None:
                self._remove = (int(m.group(1)), m.group(2) or "", len(self._row))
                self._in_remove_link = True
            if "license_paginator_next" in (a.get("class") or "").split() and href \
                    and not href.startswith("javascript:"):
                self.page.next_url = href

    def handle_endtag(self, tag):
        if tag == "a":
            self._in_remove_link = False
        elif tag == "td" and self._cell is not None:
            self._row.append(" ".join(" ".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self._end_row()

    def handle_data(self, data):
        self.text.append(data)
        if self._cell is not None and not self._in_remove_link:
            self._cell.append(data)

    def _end_row(self):
        row, remove = self._row, self._remove
        self._row = self._remove = None
        if not row:
            return
        self.page.rows += 1
        if remove:
            pkg, b64, idx = remove
            name = _decode_name(b64) or row[idx]
            others = [c for i, c in enumerate(row) if i != idx]
            self.page.removable.append(License(
                pkg, name, date=others[0] if others else "",
                acquisition=others[-1] if len(others) > 1 else ""))


def parse_page(html):
    p = _Parser()
    p.feed(html)
    p.close()
    if p._row is not None:   # unclosed last <tr>
        p._end_row()
    m = TOTAL_RE.search(" ".join("".join(p.text).split()))
    if m:
        p.page.total = int(re.sub(r"[.,]", "", m.group(1)))
    return p.page


def is_licenses_url(url):
    u = urlparse(url)
    return u.scheme == "https" and u.netloc == "store.steampowered.com" \
        and u.path.startswith("/account/licenses")


def fetch_page(web, url):
    r = web.get(url, headers={"Accept-Language": "en-US,en;q=0.9"})
    if r.status != 200:
        raise LicensesError(f"licenses page answered HTTP {r.status}")
    if not is_licenses_url(r.url):
        raise LoggedOut("Steam asked for a login; run `login` again")
    return r.url, parse_page(r.text)


def all_removable(web, on_page=lambda n, page: None):
    """Walk every licenses page; returns (removable licenses, total on account, rows seen)."""
    url, seen, found, rows, total = LICENSES_URL, set(), [], 0, None
    for n in range(1, MAX_PAGES + 1):
        final_url, page = fetch_page(web, url)
        if n > 1 and "offset=" not in urlparse(final_url).query:
            raise LicensesError("Steam sent the walk back to the first page; try again later")
        on_page(n, page)
        total = page.total if page.total is not None else total
        rows += page.rows
        for lic in page.removable:
            if lic.package_id not in seen:
                seen.add(lic.package_id)
                found.append(lic)
        if not page.next_url:
            return found, total, rows
        url = urljoin(final_url, page.next_url)
        if not is_licenses_url(url):
            raise LicensesError(f"unexpected next-page link: {url}")
    raise LicensesError(f"more than {MAX_PAGES} pages; stopping")
