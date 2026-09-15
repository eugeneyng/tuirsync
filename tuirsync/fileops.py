"""Command builders and guards for per-server file operations."""

from __future__ import annotations

import posixpath

from .config import Profile


def copy_command(src: str, dst: str) -> list[str]:
    return ["cp", "-a", "--", src, dst]


def move_command(src: str, dst: str) -> list[str]:
    return ["mv", "--", src, dst]


def delete_command(src: str) -> list[str]:
    return ["rm", "-rf", "--", src]


def parent_path(path: str) -> str:
    return posixpath.dirname(posixpath.normpath(path))


def paste_destination(src: str, target_dir: str) -> str:
    name = posixpath.basename(posixpath.normpath(src))
    return posixpath.join(target_dir, name)


def is_protected(path: str, profile: Profile) -> bool:
    """True for paths we refuse to copy/move/delete (root-ish locations)."""
    normalized = posixpath.normpath(path or "")
    if normalized in ("", ".", "/"):
        return True
    root = posixpath.normpath(profile.path or "/")
    return normalized == root
