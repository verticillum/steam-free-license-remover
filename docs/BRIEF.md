> Copied from the project backlog on 2026-12-12; now maintained here.

---
title: Steam Free License Remover
status: ready
created: 2026-12-12
updated: 2026-12-12
owner: verticillum
repo:
tags: [steam, linux, waybar, cli]
stack: [python, systemd, waybar]
effort:
priority:
---

# Steam Free License Remover

## Summary

A headless Linux recreation of the user's browser-console script
(`refs/browser-console-version.js`) that bulk-removes free licenses from their own Steam
account. No browser and no GUI if possible; while it runs, a waybar module shows that it is
running. It goes in verticillum, the user's tools org on GitHub.

## Problem

Today the script must be pasted into the browser console on
store.steampowered.com/account/licenses, with a helper pop-up window that must stay open for
hours because Steam rate-limits removals (code 84). The user wants it to run in the
background on their Linux setup instead.

## Users and context

The user only, on their Arch Linux machine with waybar, against their own Steam account.

## Success criteria

- [ ] When started, the waybar module shows the removed count within 5 s and updates it
  after each removal.
- [ ] After a full run, no purchased or gifted license is gone; only licenses that had a
  "Remove" link are.
- [ ] When stopped or rebooted mid-run, the next start continues with the remaining
  licenses without a new Steam login.

## Scope

### Must (MVP)

- Same behaviour as the browser version: walk all license pages, remove every license
  that has a "Remove" link (purchases and gifts have none, so they are never touched),
  wait and retry on rate limit,
  skip a license after 3 failed attempts, resumable because removed licenses disappear.
- Headless: no browser, no GUI.
- First login is a one-time terminal command (password + Steam Guard code); the password
  is never stored, only the refresh token.
- The waybar module is always visible: an idle state you click to start.
- Temporary tool: an install command adds the waybar module and systemd user service to
  ~/.config itself, and an uninstall command removes everything it added (module, service,
  token, state), leaving the setup as it was. When the run finishes (no removable licenses
  left) it uninstalls itself automatically.
- Logs in to Steam itself: username, password and a Steam Guard code once, then a saved
  refresh token renews the session without asking again until it expires.
- A systemd user service; clicking the waybar module starts and stops it (a CLI does too).
- The waybar module shows only how many were removed; its tooltip shows everything else
  (licenses left on account, rate-limit waits, failures, pace, elapsed time).

### Not doing

- A GUI or a browser window.
- A KEEP list: every removable free license is removed, always.
- Desktop notifications: finish, stop and errors (e.g. login expired) show only as a
  change in the waybar module.

## Constraints

- Linux (Arch, waybar). Development costs $0.
- No Steam password, cookies or tokens in the repo.
- **No paid license may ever be removed** (the user's emphasis). Only a license whose row
  has Steam's own "Remove" link is a candidate.

## Decided

- Repo: `verticillum/steam-free-license-remover` (verticillum is the user's tools org; the
  user called it "mycelium").
- Login: real Steam login (password + Steam Guard once, then saved refresh token), not a
  pasted browser cookie.
- Control: clicking the waybar module starts/stops a systemd user service.
- Waybar text: removed count only; everything else in the tooltip.
- Language: Python.
- First login: a terminal command, run once.
- Waybar module always visible, including when idle.
- The tool installs its own waybar module and service (not personal-linux-setup): it's
  temporary, and everything gets deleted when the job is done.
- License: MIT.
- On finish: auto-uninstall from the machine.
- The repo stays in verticillum afterwards, archived on GitHub as a record.

## Open questions

- [x] Where does it live ("mycelium")? → verticillum org.
- [x] How does it log in without a browser? → Real Steam login, saved refresh token.
- [x] How is it started and stopped? → Click the waybar module (systemd user service).
- [x] What does waybar show? → Just how many were removed; tooltip shows everything else.
- [x] How do finish and errors reach the user? → Waybar only, no desktop notifications.
- [x] KEEP list? → No; remove every removable free license. Make sure no paid one is removed.
- [x] Language? → Python.
- [x] How does the first Steam login happen? → Terminal command, once.
- [x] Waybar when not running? → Always visible.
- [x] Where does the waybar config go? → Temporary tool, so the tool installs it (and removes it).
- [x] License? → MIT.
- [x] What happens when the run finishes? → Auto-uninstall.
- [x] Does the repo stay after uninstall? → Yes, kept and archived.

## Risks and unknowns

- **Anthropic rules:** allowed. Automating the user's own Steam account for their own
  housekeeping is not covered by any Usage Policy restriction (no other people's accounts
  or data, no harm).
- **Third-party rules (user's decision):** Steam's Subscriber Agreement restricts automated
  access; the browser script already does this, and a headless client is the same risk in
  a different form. Removing a giveaway license can't be undone once it's no longer free.
- Logging in without a browser: Steam login (password + Steam Guard) or reusing a session
  cookie; the session expires and needs refreshing.
- Steam can change the licenses page HTML or the `removelicense` endpoint.

## First session

- A CLI that logs in once (Steam Guard) and lists the removable free licenses on the
  account without removing any, so the "never a paid license" rule can be checked against
  the real account before the first removal.

## References

- `refs/browser-console-version.js`: the user's working browser-console script; the
  behaviour, endpoints (`/account/removelicense`, result codes 1, 29, 84, 21) and pacing to
  recreate.

## Log

- 2026-12-12: created.
- 2026-12-12: round 1: repo in verticillum, real Steam login, waybar click control and display.
- 2026-12-12: round 2: success criteria, waybar-only status, no keep list, Python.
- 2026-12-12: round 3: terminal login, always-visible module, self-install/uninstall (temporary tool), MIT.
- 2026-12-12: round 4: auto-uninstall on finish; repo kept and archived.
- 2026-12-12: idea → ready
