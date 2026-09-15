"""SSH and rsync plumbing.

Authentication uses OpenSSH's ``SSH_ASKPASS`` support (with
``SSH_ASKPASS_REQUIRE=force``) so that passwords never appear on a command
line. Remote-to-remote transfers are relayed through the local machine via a
single ``rsync`` invocation with two remote specs.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .config import Profile
from .paths import askpass_path, ensure_private_dir, socket_dir

DEFAULT_PORT = 22


class SSHError(Exception):
    """Raised when an ssh or rsync command fails."""


@dataclass
class Endpoint:
    """A transfer endpoint: a profile plus a path."""

    profile: Profile
    path: str

    @property
    def is_local(self) -> bool:
        return self.profile.is_local

    @property
    def label(self) -> str:
        if self.is_local:
            return f"local:{self.path}"
        return f"{self.profile.user}@{self.profile.host}:{self.path}"


@dataclass
class TransferOptions:
    archive: bool = True
    compress: bool = False
    delete: bool = False
    dry_run: bool = False
    excludes: list[str] = field(default_factory=list)
    bwlimit: str = ""


@dataclass
class DirEntry:
    name: str
    is_dir: bool


# --------------------------------------------------------------------------- #
# askpass
# --------------------------------------------------------------------------- #

_ASKPASS_WRAPPER = """#!/bin/sh
PYTHONPATH="$TUIRSYNC_PYTHONPATH${PYTHONPATH:+:$PYTHONPATH}" \\
exec "$TUIRSYNC_ASKPASS_PYTHON" -m tuirsync.askpass "$@"
"""


def ensure_askpass() -> Path:
    """Write the askpass wrapper script and return its path."""
    path = askpass_path()
    ensure_private_dir(path.parent)
    package_parent = str(Path(__file__).resolve().parent.parent)
    content = _ASKPASS_WRAPPER
    try:
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
        os.chmod(path, 0o700)
    except OSError as exc:
        raise SSHError(f"could not write askpass helper: {exc}") from exc
    return path


def ssh_env(
    config_path: str | os.PathLike[str] | None,
    profiles: list[Profile] | None = None,
) -> dict[str, str]:
    """Environment for ssh/rsync subprocesses, wired to the askpass helper.

    ``profiles`` lets the helper answer prompts for connections that are not
    (yet) stored in the config file, such as a profile being tested before it
    is saved.
    """
    env = os.environ.copy()
    env["SSH_ASKPASS"] = str(ensure_askpass())
    env["SSH_ASKPASS_REQUIRE"] = "force"
    env.setdefault("DISPLAY", ":0")
    env["TUIRSYNC_ASKPASS_PYTHON"] = sys.executable
    env["TUIRSYNC_PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
    if config_path is not None:
        env["TUIRSYNC_CONFIG_PATH"] = str(config_path)
    if profiles:
        env["TUIRSYNC_ASKPASS_PROFILES"] = json.dumps(
            [
                {"user": p.user, "host": p.host, "password": p.password}
                for p in profiles
                if p.host
            ]
        )
    return env


# --------------------------------------------------------------------------- #
# command construction
# --------------------------------------------------------------------------- #


def _socket_name(profile: Profile) -> str:
    raw = f"{profile.user}@{profile.host}:{profile.port}"
    return re.sub(r"[^A-Za-z0-9_.-]", "_", raw)


def _control_path(profile: Profile) -> Path:
    directory = ensure_private_dir(socket_dir())
    return directory / f"{_socket_name(profile)}.sock"


def ssh_base_command(profile: Profile) -> list[str]:
    args = [
        "ssh",
        "-o",
        "ControlMaster=auto",
        "-o",
        f"ControlPath={_control_path(profile)}",
        "-o",
        "ControlPersist=300",
        "-o",
        "StrictHostKeyChecking=accept-new",
    ]
    if profile.port and profile.port != DEFAULT_PORT:
        args += ["-p", str(profile.port)]
    return args


def _ssh_target(profile: Profile) -> str:
    """The user@host (or bare host) ssh should connect to."""
    return f"{profile.user}@{profile.host}" if profile.user else profile.host


def _remote_spec(endpoint: Endpoint) -> str:
    profile = endpoint.profile
    if profile.is_local:
        return endpoint.path

    path = endpoint.path or "/"
    if not path.startswith("/"):
        path = "/" + path

    if profile.port and profile.port != DEFAULT_PORT:
        return f"ssh://{profile.user}@{profile.host}:{profile.port}{path}"
    return f"{profile.user}@{profile.host}:{path}"


def build_rsync_command(
    src: Endpoint, dst: Endpoint, options: TransferOptions
) -> list[str]:
    cmd = ["rsync"]
    if options.archive:
        cmd.append("-a")
    if options.compress:
        cmd.append("-z")
    if options.delete:
        cmd.append("--delete")
    if options.dry_run:
        cmd.append("-n")
    for pattern in options.excludes:
        if pattern:
            cmd += ["--exclude", pattern]
    if options.bwlimit:
        cmd += ["--bwlimit", options.bwlimit]
    cmd += ["--partial", "--info=progress2"]
    cmd += ["-e", "ssh -o StrictHostKeyChecking=accept-new"]
    cmd += ["--", _remote_spec(src), _remote_spec(dst)]
    return cmd


# --------------------------------------------------------------------------- #
# remote filesystem access
# --------------------------------------------------------------------------- #


def parse_ls_output(output: str) -> list[DirEntry]:
    """Parse ``ls -Ap`` output into directory entries."""
    entries: list[DirEntry] = []
    for raw in output.splitlines():
        name = raw.strip()
        if not name:
            continue
        is_dir = name.endswith("/")
        if is_dir:
            name = name[:-1]
        if name in ("", ".", ".."):
            continue
        entries.append(DirEntry(name=name, is_dir=is_dir))
    entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
    return entries


def _list_local(path: str) -> list[DirEntry]:
    target = Path(path).expanduser()
    if not target.is_dir():
        raise SSHError(f"not a directory: {target}")
    entries: list[DirEntry] = []
    try:
        with os.scandir(target) as iterator:
            for item in iterator:
                try:
                    is_dir = item.is_dir()
                except OSError:
                    is_dir = False
                entries.append(DirEntry(name=item.name, is_dir=is_dir))
    except OSError as exc:
        raise SSHError(f"could not list {target}: {exc}") from exc
    entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
    return entries


def list_directory(
    profile: Profile,
    path: str,
    config_path: str | os.PathLike[str] | None,
    timeout: float = 30.0,
) -> list[DirEntry]:
    if profile.is_local:
        return _list_local(path)

    remote_cmd = f"ls -Ap -- {shlex.quote(path or '/')}"
    cmd = ssh_base_command(profile) + [_ssh_target(profile), remote_cmd]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=ssh_env(config_path, [profile]),
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise SSHError("ssh executable not found") from exc
    except subprocess.TimeoutExpired as exc:
        raise SSHError(f"ssh timed out listing {path}") from exc

    if result.returncode != 0:
        message = (result.stderr or "").strip() or f"ssh exited {result.returncode}"
        raise SSHError(message)
    return parse_ls_output(result.stdout)


def test_connection(
    profile: Profile,
    config_path: str | os.PathLike[str] | None,
    profiles: list[Profile] | None = None,
) -> tuple[bool, str]:
    if profile.is_local:
        return True, "Local endpoint"
    if profiles is None:
        profiles = [profile]
    cmd = ssh_base_command(profile) + [_ssh_target(profile), "true"]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=ssh_env(config_path, profiles),
            timeout=30.0,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    if result.returncode == 0:
        return True, "Connection OK"
    return False, (result.stderr or "").strip() or f"ssh exited {result.returncode}"


def run_command(
    profile: Profile,
    argv: list[str],
    config_path: str | os.PathLike[str] | None,
    timeout: float = 60.0,
    profiles: list[Profile] | None = None,
) -> tuple[int, str, str]:
    """Run a command locally or over ssh, returning ``(rc, stdout, stderr)``.

    ``argv`` is a list of literal arguments; for remote hosts it is joined with
    :func:`shlex.join` so the remote shell receives the quoting correctly.
    """
    if profile.is_local:
        command = argv
        env = None
    else:
        command = ssh_base_command(profile) + [
            _ssh_target(profile),
            shlex.join(argv),
        ]
        env = ssh_env(config_path, profiles or [profile])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise SSHError(f"command not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise SSHError(f"command timed out: {shlex.join(argv)}") from exc

    return result.returncode, result.stdout, result.stderr


# --------------------------------------------------------------------------- #
# transfers
# --------------------------------------------------------------------------- #


@dataclass
class Transfer:
    """A running rsync process."""

    process: subprocess.Popen[str]
    command: list[str]

    def lines(self):
        assert self.process.stdout is not None
        for line in self.process.stdout:
            yield line

    def wait(self) -> int:
        return self.process.wait()

    def cancel(self) -> None:
        if self.process.poll() is not None:
            return
        try:
            os.killpg(os.getpgid(self.process.pid), signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            self.process.terminate()


def start_transfer(
    src: Endpoint,
    dst: Endpoint,
    options: TransferOptions,
    config_path: str | os.PathLike[str] | None,
) -> Transfer:
    command = build_rsync_command(src, dst, options)
    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            env=ssh_env(config_path, [src.profile, dst.profile]),
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        raise SSHError("rsync executable not found") from exc
    return Transfer(process=process, command=command)


_PROGRESS_RE = re.compile(r"(\d{1,3})%")


def parse_progress(line: str) -> int | None:
    """Return the percentage from an ``--info=progress2`` update, if present."""
    chunks = [part for part in line.replace("\r", "\n").split("\n") if part.strip()]
    if not chunks:
        return None
    match = _PROGRESS_RE.search(chunks[-1])
    if not match:
        return None
    value = int(match.group(1))
    return value if value <= 100 else None