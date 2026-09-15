"""``SSH_ASKPASS`` helper used to answer ssh password prompts.

OpenSSH is invoked with ``SSH_ASKPASS_REQUIRE=force`` and this module's
``main`` as the askpass program. The prompt (e.g. ``user@host's password:``)
is parsed and matched against the stored profiles.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path

_USER_HOST_RE = re.compile(r"([^\s@:()]+)@([^\s:()'\"]+)")
_HOST_ONLY_RE = re.compile(r"(?:for|password for)\s+([^\s:()]+)", re.IGNORECASE)


def parse_prompt(prompt: str) -> tuple[str | None, str | None]:
    """Extract ``(user, host)`` from an ssh password prompt."""
    match = _USER_HOST_RE.search(prompt)
    if match:
        return match.group(1), match.group(2)
    match = _HOST_ONLY_RE.search(prompt)
    if match:
        return None, match.group(1)
    return None, None


def load_profiles(config_path: str | os.PathLike[str]) -> list[dict[str, object]]:
    path = Path(config_path).expanduser()
    if not path.is_file():
        return []
    try:
        with path.open("rb") as handle:
            raw = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError):
        return []
    profiles = raw.get("profiles", {})
    if not isinstance(profiles, dict):
        return []
    return [p for p in profiles.values() if isinstance(p, dict)]


def profiles_from_env(env: dict[str, str] | None = None) -> list[dict[str, object]]:
    """Profiles passed inline by the app (e.g. a connection being tested)."""
    env = os.environ if env is None else env
    raw = env.get("TUIRSYNC_ASKPASS_PROFILES")
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def lookup_password(
    profiles: list[dict[str, object]], user: str | None, host: str | None
) -> str:
    for profile in profiles:
        profile_host = str(profile.get("host", "") or "")
        profile_user = str(profile.get("user", "") or "")
        if host and profile_host != host:
            continue
        if user and profile_user != user:
            continue
        if host or user:
            return str(profile.get("password", "") or "")
    return ""


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    prompt = argv[0] if argv else ""

    config_path = os.environ.get("TUIRSYNC_CONFIG_PATH", "")
    if not config_path:
        return 1

    user, host = parse_prompt(prompt)
    profiles = profiles_from_env() + load_profiles(config_path)
    password = lookup_password(profiles, user, host)
    if not password:
        return 1

    sys.stdout.write(password + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())