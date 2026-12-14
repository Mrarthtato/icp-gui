"""Save a synced Wi-Fi network to NetworkManager.

Talks to NetworkManager over D-Bus rather than running `nmcli`, so the password never appears
in a process's arguments. No Qt here; `save()` blocks (NetworkManager may ask for
authorisation), so call it off the UI thread."""

from __future__ import annotations

import string

from jeepney import DBusAddress, MessageFlag, new_method_call
from jeepney.io.blocking import open_dbus_connection
from jeepney.wrappers import unwrap_msg

_BUS = "org.freedesktop.NetworkManager"
_SETTINGS = DBusAddress("/org/freedesktop/NetworkManager/Settings", bus_name=_BUS,
                        interface=f"{_BUS}.Settings")


class WifiError(Exception):
    """The network couldn't be saved. The message is suitable to show to the user."""


def settings_for(ssid: str, password: str) -> dict:
    """NetworkManager connection settings for a WPA/WPA2 personal network. iCloud doesn't say
    what kind of security a network uses, and this is by far the most common."""
    raw = ssid.encode()
    if not 1 <= len(raw) <= 32:
        raise WifiError("That isn't a valid network name.")
    hex_key = len(password) == 64 and all(c in string.hexdigits for c in password)
    if not (hex_key or 8 <= len(password) <= 63):
        raise WifiError("That password isn't a valid WPA password (8 to 63 characters). "
                        "The network may use a different kind of security.")
    return {
        "connection": {"id": ("s", ssid), "type": ("s", "802-11-wireless")},
        "802-11-wireless": {"ssid": ("ay", raw)},
        "802-11-wireless-security": {"key-mgmt": ("s", "wpa-psk"), "psk": ("s", password)},
    }


def _call(conn, address, method: str, signature: str | None = None, body: tuple = ()):
    msg = new_method_call(address, method, signature, body)
    msg.header.flags |= MessageFlag.allow_interactive_authorization
    return unwrap_msg(conn.send_and_get_reply(msg, timeout=120))


def _is_saved(conn, ssid: bytes) -> bool:
    (paths,) = _call(conn, _SETTINGS, "ListConnections")
    for path in paths:
        connection = DBusAddress(path, bus_name=_BUS, interface=f"{_BUS}.Settings.Connection")
        try:
            (settings,) = _call(conn, connection, "GetSettings")
        except Exception:  # noqa: BLE001 - another user's connection, or one just removed
            continue
        saved = settings.get("802-11-wireless", {}).get("ssid")
        if saved and bytes(saved[1]) == ssid:
            return True
    return False


def save(ssid: str, password: str) -> bool:
    """Add the network. False if NetworkManager already has one with this name, which is left
    as it is."""
    settings = settings_for(ssid, password)
    try:
        with open_dbus_connection(bus="SYSTEM") as conn:
            if _is_saved(conn, ssid.encode()):
                return False
            _call(conn, _SETTINGS, "AddConnection", "a{sa{sv}}", (settings,))
    except Exception as e:  # noqa: BLE001 - no D-Bus, no NetworkManager, not authorised
        raise WifiError(f"NetworkManager couldn't save the network: {e}") from e
    return True
