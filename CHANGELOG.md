# Changelog

All notable changes to this project are documented here. Format: Keep a Changelog; SemVer.

## [0.1.0] - 2026-12-12

### Added

- `login`: one-time Steam login (password + Steam Guard code or mobile-app approval);
  saves only the refresh token and SteamID, outside the repo, mode 600.
- `list`: dry run that walks every licenses page and prints the removable free licenses
  (rows with Steam's own "Remove" link); removes nothing.
