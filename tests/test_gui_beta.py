"""The beta write features (icp_gui/beta.py). Offline: nothing is run.

Run: .venv/bin/python -m unittest tests.test_gui_beta
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from icp_gui import beta

OLD = {"site": "a.com", "username": "me", "password": "pw", "title": "A", "notes": "", "totp": ""}


class BetaTests(unittest.TestCase):
    def test_only_changes_are_sent(self):
        self.assertEqual(beta.changes(OLD, OLD), {})
        self.assertEqual(beta.changes(OLD, {**OLD, "password": "new"}), {"password": "new"})
        self.assertEqual(beta.changes(OLD, {**OLD, "password": ""}), {})
        self.assertEqual(beta.changes(OLD, OLD, remove_code=True), {"totp": ""})

    def test_dry_run_unless_asked_and_no_secrets_in_arguments(self):
        self.assertNotIn("--apply", beta.edit_arguments("a.com", "me", apply=False))
        self.assertNotIn("--apply", beta.add_arguments(apply=False))
        self.assertEqual(beta.edit_arguments("a.com", "-me", True)[-3:], ["--", "a.com", "-me"])

    def test_parse(self):
        self.assertTrue(beta.parse('noise\n{"ok": true}\n', "")["ok"])
        self.assertEqual(beta.parse("", "x\nerror: busy\n"), {"ok": False, "error": "busy"})

    def test_backend_needs_the_write_code(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"ICP_WRITE_SOURCE": d}):
            self.assertIsNone(beta.backend_dir())
            write = Path(d, "icp", "keychain", "write.py")
            write.parent.mkdir(parents=True)
            write.touch()
            self.assertEqual(beta.backend_dir(), Path(d).resolve())


if __name__ == "__main__":
    unittest.main()
