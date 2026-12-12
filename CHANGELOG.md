# Changelog

All notable changes to this project are documented here. Format: Keep a Changelog; SemVer.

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
