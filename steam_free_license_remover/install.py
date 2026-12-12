"""`install` adds the waybar module to the user's waybar config; `uninstall` takes it out
again, stops the run and deletes the saved login and progress, leaving the machine as it
was. The run itself needs no unit file (see waybar.toggle_command).

The config is edited as text, not re-serialized, so comments and layout survive and
uninstall removes exactly the text install added.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import session_store, waybar

NAME = "custom/steam-free-licenses"
REF = f'"{NAME}", '
COMMENT = "// steam-free-license-remover: added by its install, removed by its uninstall"


class InstallError(Exception):
    pass


def waybar_config(env=os.environ):
    base = Path(env.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "waybar"
    for name in ("config.jsonc", "config"):
        if (base / name).exists():
            return base / name
    raise InstallError(f"no waybar config in {base}")


def module_block(root, python=sys.executable):
    cmd = f"cd {shlex.quote(str(root))} && {shlex.quote(python)} -m steam_free_license_remover"
    module = {"exec": f"{cmd} status", "return-type": "json", "interval": 2,
              "on-click": f"{cmd} toggle"}
    return f'\n    {COMMENT}\n    "{NAME}": {json.dumps(module)}'


def add_module(text, block):
    """The config with the module first in modules-right and its definition after that list."""
    if NAME in text:
        return text
    m = re.search(r'"modules-right"\s*:\s*\[', text)
    if not m:
        raise InstallError('the waybar config has no "modules-right" list')
    close = text.index("]", m.end())
    comma = re.match(r"\s*,", text[close + 1:])
    if comma:
        at, insert = close + 1 + comma.end(), block + ","
    else:
        at, insert = close + 1, "," + block
    text = text[:at] + insert + text[at:]
    return text[:m.end()] + REF + text[m.end():]


def remove_module(text):
    """The config without what add_module added; unchanged when it isn't there."""
    text = text.replace(REF, "", 1)
    m = re.search(r"\n    " + re.escape(COMMENT) + r'\n    "' + re.escape(NAME) + r'": \{[^\n]*\}', text)
    if not m:
        return text
    start, end = m.span()
    if text[end:end + 1] == ",":
        end += 1
    elif text[start - 1:start] == ",":
        start -= 1
    return text[:start] + text[end:]


def _write(path, text):
    path = Path(path).resolve()   # write through a symlink (dotfiles repos), never replace it
    tmp = path.with_name(path.name + ".sflr-tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def reload_waybar(run=subprocess.run):
    try:
        run(["pkill", "-USR2", "-x", "waybar"])
    except OSError:
        pass


def install(config=None, root=None, python=sys.executable, run=subprocess.run, say=print):
    config = Path(config or waybar_config())
    root = root or Path(__file__).resolve().parent.parent
    old = config.read_text()
    new = add_module(old, module_block(root, python))
    if new == old:
        say(f"The waybar module is already in {config}.")
        return
    _write(config, new)
    reload_waybar(run)
    say(f"Added the waybar module to {config}; click it to start removing.")


def uninstall(config=None, state=None, stop=True, run=subprocess.run, say=print):
    """Stop the run (unless called from inside it), remove the module, delete login and progress."""
    if stop:
        run(["systemctl", "--user", "stop", waybar.UNIT], stderr=subprocess.DEVNULL)
    try:
        config = Path(config or waybar_config())
    except InstallError:
        config = None
    if config is not None:
        old = config.read_text()
        new = remove_module(old)
        if new != old:
            _write(config, new)
            reload_waybar(run)
            say(f"Removed the waybar module from {config}.")
    state = Path(state or session_store.state_dir())
    if state.exists():
        shutil.rmtree(state)
        say(f"Deleted the saved login and progress ({state}).")
    say("Uninstalled.")
