# Decisions

Format: date — question → choice (reason).

- 2026-12-12 — Where does it live? → `verticillum/steam-free-license-remover` (verticillum is the user's tools org).
- 2026-12-12 — How does it log in without a browser? → Real Steam login: password + Steam Guard once, then a saved refresh token; not a pasted browser cookie (renews itself, no re-pasting).
- 2026-12-12 — How is it started and stopped? → Clicking the waybar module starts/stops a systemd user service; a CLI does too.
- 2026-12-12 — What does waybar show? → Only the removed count; everything else in the tooltip (user's choice).
- 2026-12-12 — How do finish and errors reach the user? → Waybar only, no desktop notifications (user's choice).
- 2026-12-12 — KEEP list? → None: remove every removable free license. No paid license may ever be removed (user's emphasis).
- 2026-12-12 — Language? → Python (mature Steam login libraries, easy waybar JSON).
- 2026-12-12 — First Steam login? → A one-time terminal command; the password is never stored.
- 2026-12-12 — Waybar module when idle? → Always visible; click to start.
- 2026-12-12 — Where does the waybar config go? → The tool installs (and removes) its own module and service, because it is temporary.
- 2026-12-12 — License? → MIT.
- 2026-12-12 — On finish? → Auto-uninstall from the machine (module, service, token, state).
- 2026-12-12 — Repo after uninstall? → Kept and archived on GitHub as a record.
- 2026-12-12 — Repo visibility? → Public from the start (user's choice at project start).
- 2026-12-12 — Dependencies? → Standard library only (urllib, html.parser, hand-rolled RSA PKCS#1 v1.5 for the login password): a temporary tool needs no venv or pip install (decided by Claude, pending review).
- 2026-12-12 — Where is the session saved? → `$XDG_STATE_HOME/steam-free-license-remover/session.json` (default `~/.local/state/…`), mode 600, holding only SteamID, account name and refresh token (decided by Claude, pending review).
- 2026-12-12 — Login flow? → Steam's `IAuthenticationService` (as the web login), then `login.steampowered.com/jwt/finalizelogin` to turn the refresh token into store cookies on each run; Steam Guard by mobile code, email code or approving in the app (decided by Claude, pending review).
- 2026-12-13 — Which machine runs it? → The user's always-on devbox (a ThinkCentre), not the laptop: more reliable for a multi-day run (65,882 licenses, ~65,400 removable). The service, waybar module and token all live there, on its own waybar; the laptop keeps nothing (user's choice).
- 2026-12-13 — How does the devbox get a Steam login? → The refresh token from the first `login` was copied over SSH (mode 600) and deleted from the laptop; no second login (user's choice).
- 2026-12-12 — Where does `run` keep its progress? → `$XDG_STATE_HOME/steam-free-license-remover/progress.json` (mode 600): counters, state for the waybar module, and skipped package ids (decided by Claude, pending review).
- 2026-12-12 — Is a license skipped after 3 failures retried in a later run? → No, its id stays in the progress file so a stubborn license can't stall every restart; deleting the file retries it (decided by Claude, pending review).
- 2026-12-12 — How to try the first live removals safely? → `run --limit N` stops after N removals (decided by Claude, pending review).
- 2026-12-12 — How does the waybar click start the run? → `toggle` starts `run` with `systemd-run --user` as a transient unit and stops it with `systemctl --user stop`: no unit file to install or remove, which suits a temporary tool, and the run survives waybar restarts (decided by Claude, pending review).
- 2026-12-12 — How does the module refresh? → waybar runs `status` every 2 s (`interval`), well within the 5 s success criterion; no long-running follower process (decided by Claude, pending review).
- 2026-12-12 — What does the module show when the progress says running but the unit is gone (killed, reboot)? → Stopped, with a pointer to the journal (decided by Claude, pending review).
- 2026-12-12 — How do install and uninstall change the waybar config? → As text: the module name is put first in `modules-right` and a commented one-line definition after that list; uninstall removes exactly that text, so the file returns byte-identical, comments kept, and a symlinked config (the devbox's comes from a dotfiles repo) stays a symlink (decided by Claude, pending review).
- 2026-12-12 — What does uninstall remove? → The waybar module, the running unit, and the state folder (login token and progress); not the repo clone, which is a workspace project (decided by Claude, pending review).
- 2026-12-12 — Can a changed Steam page trigger the auto-uninstall? → No: a page with no license rows, where Steam doesn't say the account is empty, is an error, not "finished" (decided by Claude, pending review).
