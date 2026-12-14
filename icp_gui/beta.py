"""Beta: edit and add logins. This writes to iCloud Keychain, which upstream `icp` won't do.

The write code is Baaasty's (closed upstream pull requests 18 and 19), kept in a second icp
checkout next to the normal one. Only the commands here run it; reading and syncing still use
the normal, read-only `icp`. No Qt here."""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

from . import setup


def backend_dir() -> Path | None:
    """The checkout with `icp edit` / `icp add`: $ICP_WRITE_SOURCE, or `<icp checkout>-write`."""
    override = os.environ.get("ICP_WRITE_SOURCE")
    path = (Path(override).expanduser() if override
            else setup.CORE.with_name(setup.CORE.name + "-write"))
    return path.resolve() if (path / "icp" / "keychain" / "write.py").is_file() else None


def command(backend: Path, *arguments: str) -> str:
    """A shell command that runs the write backend's `icp`, to show to the user."""
    return (f"env PYTHONPATH={shlex.quote(str(backend))} {shlex.quote(sys.executable)} -m icp "
            + " ".join(shlex.quote(a) for a in arguments))


def edit_arguments(domain: str, username: str, apply: bool) -> list[str]:
    # The changes go on stdin: passwords and notes must not show up in the process list.
    return ["edit", "--stdin-json", "--json", *(["--apply"] if apply else []),
            "--", domain, username]


def add_arguments(apply: bool) -> list[str]:
    return ["add", "--stdin-json", "--json", *(["--apply"] if apply else [])]


def changes(old: dict, new: dict, remove_code: bool = False) -> dict:
    """What to send for an edit: only the fields that differ. An empty password or code means
    "leave it", so a code is removed only with `remove_code`."""
    out = {k: new[k] for k in ("username", "site", "title", "notes") if new[k] != old[k]}
    if new["password"] and new["password"] != old["password"]:
        out["password"] = new["password"]
    if remove_code:
        out["totp"] = ""
    elif new["totp"]:
        out["totp"] = new["totp"]
    return out


def parse(stdout: str, stderr: str) -> dict:
    """The backend's `--json` result, or an error made from whatever it printed instead."""
    for line in reversed(stdout.strip().splitlines()):
        try:
            result = json.loads(line)
        except ValueError:
            continue
        if isinstance(result, dict) and "ok" in result:
            return result
    last = (stderr.strip().splitlines() or ["The command gave no result."])[-1]
    return {"ok": False, "error": last.removeprefix("error: ")}


def describe(result: dict) -> str:
    """The preview of a dry run, as lines. `icp add` reports no diff, only where it would go."""
    lines = list(result.get("diff") or [])
    if not lines and "site" in result:
        lines = [f"new login: {result['site']} / {result['user']}"]
    return "\n".join(lines + [f"Warning: {w}" for w in result.get("warnings") or []])
