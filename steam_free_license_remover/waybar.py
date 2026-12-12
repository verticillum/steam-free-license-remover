"""The waybar module: `status` prints one line of waybar JSON from progress.json, `toggle`
(the click) starts or stops the run as a transient systemd user unit.

Waybar config (the install command will add it):

    "custom/steam-free-licenses": {
        "exec": "python -m steam_free_license_remover status",
        "return-type": "json", "interval": 2,
        "on-click": "python -m steam_free_license_remover toggle"
    }
"""

import html
import json
import os
import subprocess
import sys
from pathlib import Path

UNIT = "steam-free-license-remover"
LABELS = {"idle": "Idle", "running": "Running", "waiting": "Waiting", "stopped": "Stopped",
          "finished": "Finished", "error": "Error"}


def duration(seconds):
    s = max(0, int(seconds))
    d, h, m = s // 86400, s // 3600 % 24, s // 60 % 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{m}m {s % 60:02d}s"


def status(p, active, now):
    """Waybar's dict for progress `p`; `active` says whether the run's unit is running."""
    state, note = p.state, p.note
    if active and state not in ("running", "waiting"):
        state, note = "running", "Starting"
    elif not active and state in ("running", "waiting"):
        state, note = "stopped", f"Stopped unexpectedly (journalctl --user -u {UNIT})"
    lines = [f"Steam free licenses: {LABELS[state]}"]
    if note:
        lines.append(note)
    lines.append(f"Removed: {p.run_removed:,} this run, {p.removed:,} in all")
    if p.left is not None:
        lines.append(f"Left on the account: {p.left:,}")
    lines.append(f"Rate-limit waits: {p.rate_limits:,}")
    lines.append(f"Skipped after 3 failures: {len(p.failed):,}")
    if p.started is not None:
        end = now if active else (p.updated or p.started)
        elapsed = max(0.0, end - p.started)
        if elapsed >= 60:
            lines.append(f"Pace: {p.run_removed * 3600 / elapsed:,.0f} per hour")
        lines.append(f"Elapsed: {duration(elapsed)}")
    lines.append("Click to stop" if active else "Click to start")
    return {"text": str(p.removed), "alt": state, "class": state,
            "tooltip": html.escape("\n".join(lines), quote=False)}


def is_active():
    try:
        return subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
    except OSError:
        return False


def toggle_command(active, python=sys.executable, env=os.environ):
    """The command that stops the running unit, or starts `run` in a new transient one."""
    if active:
        return ["systemctl", "--user", "stop", UNIT]
    root = Path(__file__).resolve().parent.parent
    cmd = ["systemd-run", "--user", "--quiet", "--collect", f"--unit={UNIT}",
           f"--working-directory={root}", "--setenv=PYTHONUNBUFFERED=1"]
    if env.get("XDG_STATE_HOME"):
        cmd.append(f"--setenv=XDG_STATE_HOME={env['XDG_STATE_HOME']}")
    return cmd + ["--", python, "-m", "steam_free_license_remover", "run"]

