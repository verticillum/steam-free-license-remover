# Changelog

All notable changes to this project are documented here. Format: Keep a Changelog; SemVer.

## [0.4.0] - 2026-12-12

### Added

- `install`: adds the waybar module (first in `modules-right`) to your waybar config and
  reloads waybar. The config is edited as text: comments and layout are kept, and a
  symlinked config (dotfiles repo) stays a symlink.
- `uninstall`: stops the run, removes exactly what `install` added to the waybar config,
  and deletes the saved login and progress.
- When `run` finds no removable free licenses left, it uninstalls itself; the module
  disappearing from waybar is the sign that it finished.

### Fixed

- A licenses page with no license rows, where Steam doesn't say the account is empty, is
  now an error instead of "finished", so a Steam layout change can't trigger the
  uninstall.

## [0.3.0] - 2026-12-12

### Added

- `status`: prints the waybar module's JSON: the removed count as its text, and in the
  tooltip the state, the latest step, licenses left on the account, rate-limit waits,
  skipped licenses, pace and elapsed time. Its class (`idle`, `running`, `waiting`,
  `stopped`, `finished`, `error`) is there for styling. A run that died without saving
  (killed, reboot) shows as stopped.
- `toggle` (the module's click): starts `run` as a transient systemd user unit
  (`steam-free-license-remover`), or stops it when it is running.

## [0.2.0] - 2026-12-12

### Added

- `run`: removes every free license that has Steam's own "Remove" link, page by page, as
  the browser version does: waits 2 minutes and retries on Steam's rate limit, renews the
  login when the session expires, waits on lost connections, and skips a license after 3
  failed attempts. Stop it any time (Ctrl-C or SIGTERM); the next `run` continues with the
  remaining licenses without a new login. `--limit N` stops after N removals.
- Progress (removed count, rate-limit waits, skipped licenses, licenses left, current
  state) is saved to `~/.local/state/steam-free-license-remover/progress.json`.

## [0.1.0] - 2026-12-12

### Added

- `login`: one-time Steam login (password + Steam Guard code or mobile-app approval);
  saves only the refresh token and SteamID, outside the repo, mode 600.
- `list`: dry run that walks every licenses page and prints the removable free licenses
  (rows with Steam's own "Remove" link); removes nothing.
