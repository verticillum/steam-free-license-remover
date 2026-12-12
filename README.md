# Steam Free License Remover

A headless Linux tool that bulk-removes free licenses from your own Steam account, with no
browser or GUI. A waybar module starts and stops it and shows how many were removed.
Purchased and gifted licenses are never touched: only a license whose row on
store.steampowered.com/account/licenses has Steam's own "Remove" link is a candidate.

Status: login and a dry-run `list`; removal and the waybar module come next (`docs/BRIEF.md`).

## Use

Python 3.11+, standard library only (nothing to install). From the repo:

```sh
python -m steam_free_license_remover login [account]   # once: password + Steam Guard
python -m steam_free_license_remover list              # dry run: removes nothing
```

`login` asks for your password and a Steam Guard code (mobile app or email; with the
mobile app you can also press Enter and approve the login there). The password is used
once and never stored; only Steam's refresh token and your SteamID are saved, in
`~/.local/state/steam-free-license-remover/session.json` (mode 600). Run `login` again
when Steam says the saved login expired.

`list` walks every licenses page and prints one line per removable free license
(package id, date, acquisition method, name), then a summary on stderr with how many
licenses have no Remove link and are kept.

## Development

`./.local-ci` runs the checks (compile + unittest).

## License

MIT
