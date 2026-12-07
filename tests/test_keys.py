import os
import stat
import tempfile
import unittest
from unittest import mock

from ai_visibility import keys


class KeysTests(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d}, clear=False):
            os.environ.pop("GEMINI_API_KEY", None)
            path = keys.write_saved({"GEMINI_API_KEY": "AQ.abcdefghijklmnopqrstuvwxyz"})
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            keys.load_saved_keys()
            self.assertEqual(os.environ["GEMINI_API_KEY"], "AQ.abcdefghijklmnopqrstuvwxyz")

    def test_env_wins_over_file(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d, "GEMINI_API_KEY": "from-env"}):
            keys.write_saved({"GEMINI_API_KEY": "from-file-xxxxxxxxxxxxxxxx"})
            keys.load_saved_keys()
            self.assertEqual(os.environ["GEMINI_API_KEY"], "from-env")

    def test_clean(self):
        self.assertEqual(keys.clean(' "AQ.key" '), "AQ.key")
        self.assertEqual(keys.clean("export GEMINI_API_KEY=AQ.key"), "AQ.key")


if __name__ == "__main__":
    unittest.main()
