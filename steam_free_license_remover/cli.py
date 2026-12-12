"""Command line: `login` once, then `list` (dry run, removes nothing)."""

import argparse
import getpass
import sys

from . import __version__, auth, licenses, session_store
from .web import Web


def cmd_login(args):
    account = args.account or input("Steam account name: ").strip()
    password = getpass.getpass("Steam password (used once, never stored): ")

    def ask_code(kind, can_confirm):
        where = "the Steam mobile app" if kind == "app" else "the email Steam just sent"
        extra = " (or press Enter and approve in the app)" if can_confirm else ""
        return input(f"Steam Guard code from {where}{extra}: ")

    web = Web()
    session = auth.login(web, account, password, ask_code, say=print)
    del password
    auth.web_login(web, session)
    _, page = licenses.fetch_page(web, licenses.LICENSES_URL)
    session_store.save(session)
    print(f"Logged in. Session saved to {session_store.session_path()} (mode 600).")
    if page.total is not None:
        print(f"Your account has {page.total} licenses. Run `list` to see the removable ones.")
    return 0


def _web_session():
    session = session_store.load()
    if not session:
        raise auth.LoginError("not logged in; run `steam-free-license-remover login` first")
    web = Web()
    auth.web_login(web, session)
    return web


def cmd_list(args):
    web = _web_session()
    progress = (lambda n, page: print(f"page {n}: {len(page.removable)} removable", file=sys.stderr))
    found, total, rows = licenses.all_removable(web, on_page=progress)
    for lic in found:
        print(f"{lic.package_id}\t{lic.date}\t{lic.acquisition}\t{lic.name}")
    kept = rows - len(found)
    print(f"\n{len(found)} removable free licenses; {kept} without a Remove link are kept"
          + (f" ({total} on the account)." if total is not None else "."), file=sys.stderr)
    print("Dry run: nothing was removed.", file=sys.stderr)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="steam-free-license-remover",
                                description="Bulk-remove free licenses from your own Steam account.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("login", help="log in once (password + Steam Guard); saves only a refresh token")
    lp.add_argument("account", nargs="?", help="Steam account name")
    lp.set_defaults(func=cmd_login)
    sub.add_parser("list", help="dry run: print the removable free licenses, remove nothing") \
        .set_defaults(func=cmd_list)
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (auth.LoginError, licenses.LicensesError) as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except OSError as e:
        print(f"error: no connection to Steam ({e})", file=sys.stderr)
        return 1
