# Steam Free License Remover

A headless Linux tool that bulk-removes free licenses from your own Steam account, with no
browser or GUI. A waybar module starts and stops it and shows how many were removed.
Purchased and gifted licenses are never touched: only a license whose row on
store.steampowered.com/account/licenses has Steam's own "Remove" link is a candidate.

Status: complete: login, a dry-run `list`, `run`, the waybar module, install and uninstall (`docs/BRIEF.md`).

## Use

Python 3.11+, standard library only (nothing to install). From the repo:

```sh
python -m steam_free_license_remover login [account]   # once: password + Steam Guard
python -m steam_free_license_remover list              # dry run: removes nothing
python -m steam_free_license_remover run [--limit N]   # remove them (resumable)
```

`login` asks for your password and a Steam Guard code (mobile app or email; with the
mobile app you can also press Enter and approve the login there). The password is used
once and never stored; only Steam's refresh token and your SteamID are saved, in
`~/.local/state/steam-free-license-remover/session.json` (mode 600). Run `login` again
when Steam says the saved login expired.

`list` walks every licenses page and prints one line per removable free license
(package id, date, acquisition method, name), then a summary on stderr with how many
licenses have no Remove link and are kept.

`run` removes every license that has a Remove link, one at a time (3 s apart), starting
again from the first page after each page, so removed licenses drop out and a restart
continues where it stopped. On Steam's rate limit (code 84) it waits 2 minutes and retries
the same license; when the session expires (code 21) it renews the login from the saved
token; a license that fails 3 times is skipped and not retried in later runs. Ctrl-C or
SIGTERM stops it within a second. `--limit N` stops after N removals. Progress is kept in
`~/.local/state/steam-free-license-remover/progress.json` (mode 600).

## Waybar module

```sh
python -m steam_free_license_remover install     # add the module to waybar
python -m steam_free_license_remover uninstall   # stop, remove the module, delete login and progress
```

`install` puts `custom/steam-free-licenses` first in `modules-right` of
`~/.config/waybar/config.jsonc` (or `config`), with its definition after that list, and
reloads waybar. The module shows the removed count (all runs); the tooltip shows the state
and everything else. It refreshes every 2 s by running `status`.

Clicking it runs `toggle`: it starts `run` as a transient systemd user unit named
`steam-free-license-remover` (its output is in `journalctl --user -u
steam-free-license-remover`), or stops it if it is running. The module's CSS class is the
state: `idle`, `running`, `waiting`, `stopped`, `finished` or `error`.

When `run` finds no removable free licenses left, it uninstalls itself: the module
disappears from waybar, and the saved login and progress are deleted. The repo clone is
left in place.

## Development

`./.local-ci` runs the checks (compile + unittest).

## License

MIT
