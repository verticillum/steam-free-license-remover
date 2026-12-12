# Decisions

Format: date — question → choice (reason).

- 2026-12-12 — Where does it live? → `verticillum/steam-free-license-remover` (verticillum is the user's tools org, "mycelium").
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
