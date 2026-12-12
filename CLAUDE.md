# steam-free-license-remover

A headless Linux recreation of the user's browser-console script
(`docs/refs/browser-console-version.js`) that bulk-removes free licenses from their own
Steam account. No browser and no GUI; while it runs, a waybar module shows the removed
count. Temporary tool: it uninstalls itself from the machine when the run finishes.

The spec is `docs/BRIEF.md`; decisions are in `docs/DECISIONS.md`.

The repo is **public**: never commit a Steam password, refresh token, cookie or account data.

## Not doing

- A GUI or a browser window.
- A KEEP list: every removable free license is removed, always.
- Desktop notifications: finish, stop and errors (e.g. login expired) show only as a
  change in the waybar module.

## Constraints

- Linux (Arch, waybar), installed and run on the user's devbox (ThinkCentre), not the laptop. Development costs $0.
- No Steam password, cookies or tokens in the repo.
- **No paid license may ever be removed** (the user's emphasis). Only a license whose row
  has Steam's own "Remove" link is a candidate.
