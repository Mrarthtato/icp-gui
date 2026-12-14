"""Saving Wi-Fi networks (icp_gui/wifi.py). Offline: D-Bus is mocked.

Run: .venv/bin/python -m unittest tests.test_gui_wifi
"""

import contextlib
import unittest
from unittest import mock

from icp_gui import wifi


class SettingsTests(unittest.TestCase):
    def test_wpa_personal(self):
        s = wifi.settings_for("Home-WiFi", "correct horse")
        self.assertEqual(s["802-11-wireless"]["ssid"], ("ay", b"Home-WiFi"))
        self.assertEqual(s["802-11-wireless-security"]["psk"], ("s", "correct horse"))

    def test_accepts_raw_hex_key(self):
        wifi.settings_for("x", "a1" * 32)

    def test_rejects_what_networkmanager_would(self):
        for ssid, password in (("", "password1"), ("x" * 33, "password1"), ("x", "short"),
                               ("x", "g" * 64)):
            with self.assertRaises(wifi.WifiError):
                wifi.settings_for(ssid, password)


class SaveTests(unittest.TestCase):
    def save(self, saved: bool):
        calls = []

        def call(conn, address, method, signature=None, body=()):
            calls.append(method)
            if method == "ListConnections":
                return (["/c/1"],)
            if method == "GetSettings":
                ssid = b"Home" if saved else b"Other"
                return ({"802-11-wireless": {"ssid": ("ay", ssid)}},)
            return ("/c/2",)

        with mock.patch.object(wifi, "open_dbus_connection",
                               lambda **_: contextlib.nullcontext()), \
                mock.patch.object(wifi, "_call", call):
            return wifi.save("Home", "password1"), calls

    def test_adds(self):
        result, calls = self.save(saved=False)
        self.assertTrue(result)
        self.assertIn("AddConnection", calls)

    def test_leaves_an_existing_network_alone(self):
        result, calls = self.save(saved=True)
        self.assertFalse(result)
        self.assertNotIn("AddConnection", calls)


if __name__ == "__main__":
    unittest.main()
