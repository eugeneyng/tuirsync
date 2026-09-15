"""Filesystem locations used by tuirsync.

Config location resolution order:

1. ``--config PATH`` (CLI)
2. ``TUIRSYNC_CONFIG`` environment variable
3. a small pointer file under the XDG config dir
4. first-run picker (handled by the app)
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

APP_NAME = "tuirsync"


def xdg_config_home() -> Path:
    value = os.environ.get("XDG_CONFIG_HOME")
    if value:
        return Path(value).expanduser()
    return Path.home() / ".config"


def xdg_cache_home() -> Path:
    value = os.environ.get("XDG_CACHE_HOME")
    if value:
        return Path(value).expanduser()
    return Path.home() / ".cache"


def default_config_path() -> Path:
    return xdg_config_home() / APP_NAME / "config.toml"


def pointer_path() -> Path:
    return xdg_config_home() / APP_NAME / "location"


def cache_dir() -> Path:
    return xdg_cache_home() / APP_NAME


def askpass_path() -> Path:
    return cache_dir() / "askpass"


def socket_dir() -> Path:
    """A short directory for SSH ControlMaster sockets.

    Unix domain socket paths have a low length limit, so keep this out of the
    (potentially deep) XDG cache tree.
    """
    return Path(tempfile.gettempdir()) / f"{APP_NAME}-{os.getuid()}"


def ensure_private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


def resolve_config_path(cli_path: str | os.PathLike[str] | None = None) -> Path | None:
    """Return the configured config path, or ``None`` if none is set yet."""
    if cli_path:
        return Path(cli_path).expanduser()

    env_value = os.environ.get("TUIRSYNC_CONFIG")
    if env_value:
        return Path(env_value).expanduser()

    pointer = pointer_path()
    if pointer.is_file():
        try:
            text = pointer.read_text(encoding="utf-8").strip()
        except OSError:
            return None
        if text:
            return Path(text).expanduser()

    return None


def save_pointer(config_path: Path) -> None:
    """Persist the chosen config path in the pointer file (mode 0600)."""
    pointer = pointer_path()
    ensure_private_dir(pointer.parent)
    pointer.write_text(str(config_path), encoding="utf-8")
    try:
        os.chmod(pointer, 0o600)
    except OSError:
        pass