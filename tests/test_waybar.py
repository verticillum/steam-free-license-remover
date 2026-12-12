import json
import tempfile
import unittest
from pathlib import Path

from steam_free_license_remover import remover, waybar
from steam_free_license_remover.remover import Progress

T0 = 1_800_000_000.0


class StatusTest(unittest.TestCase):
    def test_idle_with_no_progress_file(self):
        s = waybar.status(Progress(), active=False, now=T0)
        self.assertEqual(s, {
            "text": "0", "alt": "idle", "class": "idle",
            "tooltip": "Steam free licenses: Idle\nRemoved: 0 this run, 0 in all\n"
                       "Rate-limit waits: 0\nSkipped after 3 failures: 0\nClick to start"})

    def test_running_shows_count_and_everything_else_in_the_tooltip(self):
        p = Progress(state="waiting", note="Steam rate limit; retrying at 14:02", removed=1234,
                     run_removed=600, rate_limits=7, left=64643, failed={"9": "X"},
                     started=T0 - 7200, updated=T0 - 5)
        s = waybar.status(p, active=True, now=T0)
        self.assertEqual((s["text"], s["class"], s["alt"]), ("1234", "waiting", "waiting"))
        self.assertEqual(s["tooltip"].split("\n"), [
            "Steam free licenses: Waiting",
            "Steam rate limit; retrying at 14:02",
            "Removed: 600 this run, 1,234 in all",
            "Left on the account: 64,643",
            "Rate-limit waits: 7",
            "Skipped after 3 failures: 1",
            "Pace: 300 per hour",
            "Elapsed: 2h 00m",
            "Click to stop",
        ])

    def test_stopped_run_measures_elapsed_to_its_last_update(self):
        p = Progress(state="stopped", note="Stopped", removed=5, run_removed=5,
                     started=T0 - 3600, updated=T0 - 3000)
        s = waybar.status(p, active=False, now=T0)
        self.assertEqual(s["class"], "stopped")
        self.assertIn("Elapsed: 10m 00s", s["tooltip"])
        self.assertIn("Pace: 30 per hour", s["tooltip"])
        self.assertTrue(s["tooltip"].endswith("Click to start"))

    def test_running_state_without_a_running_unit_is_shown_as_stopped(self):
        s = waybar.status(Progress(state="running", note="Removing A", removed=3), active=False, now=T0)
        self.assertEqual((s["text"], s["class"]), ("3", "stopped"))
        self.assertIn("Stopped unexpectedly", s["tooltip"])
        self.assertNotIn("Removing A", s["tooltip"])

    def test_unit_just_started_is_running(self):
        s = waybar.status(Progress(state="finished", note="done"), active=True, now=T0)
        self.assertEqual(s["class"], "running")
        self.assertIn("\nStarting\n", s["tooltip"])

    def test_finished_and_error_states(self):
        s = waybar.status(Progress(state="finished", note="No removable free licenses are left",
                                   removed=65400), active=False, now=T0)
        self.assertEqual((s["text"], s["class"]), ("65400", "finished"))
        s = waybar.status(Progress(state="error", note="Steam keeps rejecting the session; run `login` again"),
                          active=False, now=T0)
        self.assertEqual(s["class"], "error")
        self.assertIn("run `login` again", s["tooltip"])

    def test_tooltip_escapes_pango_markup(self):
        s = waybar.status(Progress(state="stopped", note="Removed Tom & Jerry <Demo>"), active=False, now=T0)
        self.assertIn("Removed Tom &amp; Jerry &lt;Demo&gt;", s["tooltip"])

    def test_status_from_a_saved_progress_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "progress.json"
            path.write_text(json.dumps({
                "state": "stopped", "note": "Stopped after 5 removals (--limit)", "removed": 5,
                "run_removed": 5, "rate_limits": 0, "left": 65877, "failed": {},
                "started": T0 - 16, "updated": T0}))
            s = waybar.status(remover.load_progress(path), active=False, now=T0 + 100)
            self.assertEqual(s["text"], "5")
            self.assertIn("Stopped after 5 removals (--limit)\n", s["tooltip"])
            self.assertIn("Left on the account: 65,877", s["tooltip"])
            self.assertIn("Elapsed: 0m 16s", s["tooltip"])
            path.write_text('{"state": "bogus", "started": true, "note": 3}')
            s = waybar.status(remover.load_progress(path), active=False, now=T0)
            self.assertEqual(s["class"], "idle")
            self.assertNotIn("Elapsed", s["tooltip"])


class DurationTest(unittest.TestCase):
    def test_formats(self):
        self.assertEqual([waybar.duration(s) for s in (-1, 59, 3599, 3660, 90000)],
                         ["0m 00s", "0m 59s", "59m 59s", "1h 01m", "1d 1h"])


class ToggleTest(unittest.TestCase):
    def test_stops_a_running_unit(self):
        self.assertEqual(waybar.toggle_command(True),
                         ["systemctl", "--user", "stop", "steam-free-license-remover"])

    def test_starts_run_in_a_transient_unit(self):
        root = str(Path(waybar.__file__).resolve().parent.parent)
        cmd = waybar.toggle_command(False, python="/usr/bin/python", env={"XDG_STATE_HOME": "/s"})
        self.assertEqual(cmd, [
            "systemd-run", "--user", "--quiet", "--collect", "--unit=steam-free-license-remover",
            f"--working-directory={root}", "--setenv=PYTHONUNBUFFERED=1", "--setenv=XDG_STATE_HOME=/s",
            "--", "/usr/bin/python", "-m", "steam_free_license_remover", "run"])
        self.assertNotIn("--setenv=XDG_STATE_HOME=/s", waybar.toggle_command(False, env={}))


if __name__ == "__main__":
    unittest.main()
