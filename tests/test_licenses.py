import base64
import unittest

from steam_free_license_remover import licenses
from steam_free_license_remover.web import Response
from tests.fakes import FakeWeb


def b64(name):
    return base64.b64encode(name.encode()).decode()


def row(date, name, acq, remove_id=None, encoded=True):
    link = ""
    if remove_id is not None:
        arg = f", '{b64(name)}'" if encoded else ""
        link = (f'<div class="free_license_remove_link"><a href="javascript:RemoveFreeLicense( '
                f'{remove_id}{arg} );">Remove</a></div>')
    return (f'<tr><td class="license_date_col">{date}</td><td>{link}\n {name}\n</td>'
            f'<td class="license_acquisition_col">{acq}</td></tr>')


def page(rows, total=None, next_href=None):
    head = f"<div>Showing licenses 1 - {len(rows)} of {total}</div>" if total is not None else ""
    nxt = f'<a class="pagebtn license_paginator_next" href="{next_href}">&gt;</a>' if next_href else ""
    return (f"<html><body>{head}<table class=\"account_table\"><tr><th>Date</th><th>Item</th>"
            f"<th>Acquisition Method</th></tr>{''.join(rows)}</table>{nxt}</body></html>")


class ParsePageTest(unittest.TestCase):
    def test_only_rows_with_remove_link_are_removable(self):
        html = page([
            row("5 Dec, 2023", "Paid Game", "Steam Store"),
            row("6 Dec, 2023", "Gifted Game", "Gift/Guest Pass"),
            row("7 Dec, 2023", "Free Weekend Thing", "Complimentary", remove_id=111),
        ], total="1,234")
        p = licenses.parse_page(html)
        self.assertEqual(p.rows, 3)
        self.assertEqual(p.total, 1234)
        self.assertEqual(p.removable, [licenses.License(111, "Free Weekend Thing", "7 Dec, 2023", "Complimentary")])
        self.assertIsNone(p.next_url)

    def test_name_from_base64_handles_utf8(self):
        p = licenses.parse_page(page([row("1 Jan, 2024", "Café — Demo ™", "Complimentary", remove_id=7)]))
        self.assertEqual(p.removable[0].name, "Café — Demo ™")

    def test_name_falls_back_to_cell_text_without_base64(self):
        p = licenses.parse_page(page([row("1 Jan, 2024", "Plain Name", "Complimentary", 9, encoded=False)]))
        self.assertEqual(p.removable[0].name, "Plain Name")

    def test_next_link_is_read_and_javascript_links_ignored(self):
        p = licenses.parse_page(page([], next_href="?offset=100&amp;cursor=abc"))
        self.assertEqual(p.next_url, "?offset=100&cursor=abc")
        p = licenses.parse_page(page([], next_href="javascript:void(0)"))
        self.assertIsNone(p.next_url)

    def test_remove_link_outside_a_table_row_is_ignored(self):
        html = '<a href="javascript:RemoveFreeLicense( 5 );">Remove</a>'
        self.assertEqual(licenses.parse_page(html).removable, [])

    def test_non_numeric_id_is_not_removable(self):
        html = page(['<tr><td>x</td><td><a href="javascript:RemoveFreeLicense( abc );">Remove</a> N</td></tr>'])
        self.assertEqual(licenses.parse_page(html).removable, [])


class WalkTest(unittest.TestCase):
    URL = licenses.LICENSES_URL

    def test_walks_all_pages_and_dedupes(self):
        p1 = page([row("d", "A", "Complimentary", 1), row("d", "Paid", "Steam Store")], 4, "?offset=2&cursor=x")
        p2 = page([row("d", "A", "Complimentary", 1), row("d", "B", "Complimentary", 2)], 4)
        web = FakeWeb([
            ("GET", self.URL + "?offset=2", lambda u, d: Response(200, u, p2)),
            ("GET", self.URL, lambda u, d: Response(200, u, p1)),
        ])
        found, total, rows = licenses.all_removable(web)
        self.assertEqual([l.package_id for l in found], [1, 2])
        self.assertEqual((total, rows), (4, 4))

    def test_login_redirect_is_an_error(self):
        web = FakeWeb([("GET", self.URL, lambda u, d: Response(200, "https://store.steampowered.com/login/", ""))])
        with self.assertRaisesRegex(licenses.LicensesError, "login"):
            licenses.all_removable(web)

    def test_bounce_back_to_first_page_is_an_error(self):
        p1 = page([], 2, "?offset=100&cursor=x")
        web = FakeWeb([("GET", self.URL, lambda u, d: Response(200, self.URL, p1))])
        with self.assertRaisesRegex(licenses.LicensesError, "first page"):
            licenses.all_removable(web)

    def test_next_link_off_site_is_refused(self):
        p1 = page([], 2, "https://evil.example/account/licenses/?offset=1")
        web = FakeWeb([("GET", self.URL, lambda u, d: Response(200, u, p1))])
        with self.assertRaisesRegex(licenses.LicensesError, "unexpected"):
            licenses.all_removable(web)


if __name__ == "__main__":
    unittest.main()
