# iCloud Passwords for Linux – desktop app

A Qt desktop app for [iCloud Keychain for Linux](https://github.com/Sank6/iCloud-Keychain-for-Linux)
(`icp`): a window over the same vault, with search, copy, live verification codes, Wi-Fi networks,
shared groups and Hide My Email addresses, plus guided setup for the anisette server, sign-in
and the browser extension.

![iCloud Passwords desktop app](docs/gui.png)

It uses only `icp`'s public API (`icp.api`), so it's read-only and offline like `icp show`.
**Sync now** runs `icp sync`, so pacing and locking are unchanged, and signing in stays in the
terminal (`icp login`).

## Install

You need a working `icp` first: follow its README to install it from a source checkout and run
`icp login`. Then install this app into the same virtualenv, so it finds that `icp` and its
browser extension files:

```
git clone https://github.com/Mrarthtato/icp-gui
cd iCloud-Keychain-for-Linux               # the icp checkout
.venv/bin/pip install -e ../icp-gui
../icp-gui/desktop/install.sh              # optional: add it to your application menu
```

Run it with `.venv/bin/icp-gui`. If `icp` isn't an editable install from its checkout, set
`ICP_SOURCE` to the checkout so the Browser Extension page can find `extension/` and `host/`.

## What's in it

- **Passwords:** sidebar sections for All Passwords, Verification Codes, Shared Groups, Wi-Fi
  and Hide My Email. Search covers title, site, username, group and notes, never passwords.
  Click a field to copy it. A Wi-Fi network can be saved to NetworkManager, as a WPA/WPA2
  personal network. The list reloads by itself when a sync from the browser helper or
  a terminal updates the vault. Light and dark themes follow the system or can be set in
  Settings.
- **Settings:** a setup checklist (anisette server, sign-in, sync, keyring, browser autofill,
  menu entry) with one-click fixes or a command to copy. Also how long copied secrets stay on
  the clipboard, the anisette server address and service, opening the app at login, and
  account details.
- **Browser Extension:** finds Firefox, Zen, LibreWolf, Floorp, Waterfox, Chrome, Chromium,
  Brave, Edge, Vivaldi, Opera, Helium and Thorium, including Flatpak and Snap installs. It
  shows whether autofill is set up in each, and walks you through adding the extension.

### Beta: editing and adding logins

Off by default, under Settings, Beta. Turning it on means holding a red box for three seconds and
typing "I understand the risks". **It writes to your real iCloud Keychain**, so a bug can
corrupt or lose entries on all your devices. Every save is previewed and confirmed first.

Upstream `icp` is read-only, so this needs a second checkout containing the write code from its
closed pull requests [18](https://github.com/Sank6/iCloud-Keychain-for-Linux/pull/18) and
[19](https://github.com/Sank6/iCloud-Keychain-for-Linux/pull/19), placed next to the normal one
with `-write` added to its name (or pointed to by `ICP_WRITE_SOURCE`). Reading and syncing keep
using the normal checkout. Shared group entries and Wi-Fi networks can't be edited.

Keyboard: **Ctrl+F** search, **Ctrl+C** copy password (from the list), **Ctrl+B** copy
username, **Ctrl+T** copy code, **Ctrl+R** sync.

## Security

- Copied passwords and codes are hidden from KDE's clipboard history and cleared after the
  chosen time, or on quit.
- Hidden passwords show a fixed-length mask, so their length isn't shown.
- Every action that changes the system asks first and explains what it changes.

## Tests

The Qt-free modules are tested without a display or PySide6:

```
.venv/bin/python -m pytest -q tests
```
