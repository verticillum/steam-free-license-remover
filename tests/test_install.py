import json
import re
import tempfile
import unittest
from pathlib import Path

from steam_free_license_remover import install

CONFIG = """// my bar
{
    "layer": "top",
    "modules-left": ["hyprland/workspaces"],
    "modules-right": ["tray", "cpu", "clock"],

    "cpu": { "interval": 3 }, // comment kept
    "clock": {}
}
"""

LAST = """{
    "modules-left": [],
    "modules-right": [ "clock" ]
}
"""


def strip_jsonc(text):
    return json.loads(re.sub(r"//[^\n]*", "", text))


class EditTest(unittest.TestCase):
    block = install.module_block("/repo dir", python="/usr/bin/python")

    def test_adds_module_first_on_the_right_and_its_definition(self):
        new = install.add_module(CONFIG, self.block)
        cfg = strip_jsonc(new)
        self.assertEqual(cfg["modules-right"], ["custom/steam-free-licenses", "tray", "cpu", "clock"])
        self.assertEqual(cfg["custom/steam-free-licenses"], {
            "exec": "cd '/repo dir' && /usr/bin/python -m steam_free_license_remover status",
            "return-type": "json", "interval": 2,
            "on-click": "cd '/repo dir' && /usr/bin/python -m steam_free_license_remover toggle"})
        self.assertEqual(cfg["cpu"], {"interval": 3})
        self.assertIn("// comment kept", new)

    def test_round_trip_is_byte_identical_and_install_is_idempotent(self):
        for text in (CONFIG, LAST):
            new = install.add_module(text, self.block)
            self.assertEqual(install.add_module(new, self.block), new)
            self.assertIn("custom/steam-free-licenses", strip_jsonc(new))
            self.assertEqual(install.remove_module(new), text)
            self.assertEqual(install.remove_module(text), text)

    def test_no_modules_right_is_an_error(self):
        with self.assertRaisesRegex(install.InstallError, "modules-right"):
            install.add_module('{"modules-left": []}', self.block)


class FilesTest(unittest.TestCase):
    def test_install_then_uninstall_restores_everything(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "dotfiles").mkdir()
            real = d / "dotfiles" / "config.jsonc"
            real.write_text(CONFIG)
            (d / "waybar").mkdir()
            link = d / "waybar" / "config.jsonc"
            link.symlink_to(real)
            state = d / "state"
            state.mkdir()
            (state / "session.json").write_text("{}")
            calls = []
            run = lambda cmd, **kw: calls.append(cmd)   # noqa: E731

            self.assertEqual(install.waybar_config({"XDG_CONFIG_HOME": str(d)}), link)
            install.install(link, root="/r", python="py", run=run, say=lambda m: None)
            self.assertTrue(link.is_symlink())
            self.assertIn("custom/steam-free-licenses", strip_jsonc(real.read_text()))
            self.assertEqual(calls, [["pkill", "-USR2", "-x", "waybar"]])

            calls.clear()
            install.uninstall(link, state, run=run, say=lambda m: None)
            self.assertEqual(real.read_text(), CONFIG)
            self.assertTrue(link.is_symlink())
            self.assertFalse(state.exists())
            self.assertEqual(calls, [["systemctl", "--user", "stop", "steam-free-license-remover"],
                                     ["pkill", "-USR2", "-x", "waybar"]])

            calls.clear()
            install.uninstall(link, state, stop=False, run=run, say=lambda m: None)
            self.assertEqual(calls, [])
            self.assertEqual(real.read_text(), CONFIG)

    def test_missing_config(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(install.InstallError, "no waybar config"):
                install.waybar_config({"XDG_CONFIG_HOME": d})


if __name__ == "__main__":
    unittest.main()
