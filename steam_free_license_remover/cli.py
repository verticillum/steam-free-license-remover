"""Command line: `login` once, `list` (dry run, removes nothing), then `run`."""

import argparse
import getpass
import json
import signal
import subprocess
import sys
import time

from . import __version__, auth, install, licenses, remover, session_store, waybar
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


def cmd_run(args):
    session = session_store.load()
    if not session:
        raise auth.LoginError("not logged in; run `steam-free-license-remover login` first")
    stop = []

    def on_signal(signum, frame):
        stop.append(signum)

    signal.signal(signal.SIGINT, on_signal)
    signal.signal(signal.SIGTERM, on_signal)
    runner = remover.Runner(
        Web(), session, remover.load_progress(), save=remover.save_progress,
        stop=lambda: bool(stop), say=lambda msg: print(msg, flush=True), limit=args.limit)
    result = runner.run()
    p = runner.p
    print(f"{p.state}: {p.note}. Removed {p.run_removed} this run ({p.removed} in all), "
          f"{p.rate_limits} rate-limit waits, {len(p.failed)} skipped"
          + (f", {p.left} licenses left on the account." if p.left is not None else "."), flush=True)
    if result == remover.FINISHED:
        print("No removable free licenses are left: uninstalling.", flush=True)
        install.uninstall(stop=False, say=lambda msg: print(msg, flush=True))
    return 0 if result in (remover.FINISHED, remover.STOPPED, remover.LIMIT) else 1


def cmd_status(args):
    print(json.dumps(waybar.status(remover.load_progress(), waybar.is_active(), time.time())))
    return 0


def cmd_toggle(args):
    return subprocess.run(waybar.toggle_command(waybar.is_active())).returncode


def cmd_install(args):
    install.install()
    return 0


def cmd_uninstall(args):
    install.uninstall()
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
    rp = sub.add_parser("run", help="remove every free license that has a Remove link (resumable)")
    rp.add_argument("--limit", type=int, metavar="N", help="stop after N removals")
    rp.set_defaults(func=cmd_run)
    sub.add_parser("status", help="print the waybar module's JSON (removed count, tooltip, state)") \
        .set_defaults(func=cmd_status)
    sub.add_parser("toggle", help="start `run` as a systemd user unit, or stop it (the waybar click)") \
        .set_defaults(func=cmd_toggle)
    sub.add_parser("install", help="add the waybar module to your waybar config") \
        .set_defaults(func=cmd_install)
    sub.add_parser("uninstall", help="stop the run, remove the waybar module, delete login and progress") \
        .set_defaults(func=cmd_uninstall)
    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (auth.LoginError, licenses.LicensesError, install.InstallError) as e:
        print(f"error: {e.args[0]}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except OSError as e:
        print(f"error: no connection to Steam ({e})", file=sys.stderr)
        return 1
