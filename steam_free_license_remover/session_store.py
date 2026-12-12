"""The saved Steam session: refresh token and SteamID, kept outside the repo."""

import json
import os
from pathlib import Path


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "steam-free-license-remover"


def session_path():
    return state_dir() / "session.json"


def save(session, path=None):
    path = Path(path or session_path())
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(session, f)
    os.replace(tmp, path)


def load(path=None):
    """The saved session dict, or None when there is none or it is unreadable."""
    try:
        data = json.loads(Path(path or session_path()).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not all(isinstance(data.get(k), str) and data[k]
                                             for k in ("steamid", "refresh_token")):
        return None
    return data
