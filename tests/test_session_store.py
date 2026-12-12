import os
import stat
import tempfile
import unittest
from pathlib import Path

from steam_free_license_remover import session_store


class SessionStoreTest(unittest.TestCase):
    def test_save_is_private_and_loads_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sub" / "session.json"
            session_store.save({"steamid": "1", "refresh_token": "t"}, path)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(session_store.load(path), {"steamid": "1", "refresh_token": "t"})

    def test_missing_or_broken_is_none(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "session.json"
            self.assertIsNone(session_store.load(path))
            path.write_text("{not json")
            self.assertIsNone(session_store.load(path))
            path.write_text('{"steamid": "1"}')
            self.assertIsNone(session_store.load(path))

    def test_path_follows_xdg_state_home(self):
        old = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = "/x/state"
        try:
            self.assertEqual(str(session_store.session_path()),
                             "/x/state/steam-free-license-remover/session.json")
        finally:
            if old is None:
                del os.environ["XDG_STATE_HOME"]
            else:
                os.environ["XDG_STATE_HOME"] = old


if __name__ == "__main__":
    unittest.main()
