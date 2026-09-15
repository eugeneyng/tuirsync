"""Connection profiles and their TOML-backed storage.

.. warning::
   Passwords are stored in plaintext in the config file. tuirsync enforces
   ``0700`` on the directory and ``0600`` on the file, but you should not commit
   the config to version control or sync it to cloud storage.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path

import tomli_w

from .paths import ensure_private_dir


class ConfigError(Exception):
    """Raised when the config file cannot be read or is invalid."""


@dataclass
class Profile:
    """A single connection endpoint.

    A profile with an empty ``host`` represents the local machine.
    """

    name: str
    host: str = ""
    user: str = ""
    port: int = 22
    password: str = ""
    path: str = "/"

    @property
    def is_local(self) -> bool:
        return not self.host

    def label(self) -> str:
        if self.is_local:
            return f"local:{self.path}"
        return f"{self.user}@{self.host}:{self.path}"

    def to_toml(self) -> dict[str, object]:
        return {
            "host": self.host,
            "user": self.user,
            "port": self.port,
            "password": self.password,
            "path": self.path,
        }

    @classmethod
    def from_toml(cls, name: str, data: dict[str, object]) -> "Profile":
        try:
            port = int(data.get("port", 22) or 22)
        except (TypeError, ValueError):
            port = 22
        return cls(
            name=name,
            host=str(data.get("host", "") or ""),
            user=str(data.get("user", "") or ""),
            port=port,
            password=str(data.get("password", "") or ""),
            path=str(data.get("path", "/") or "/"),
        )


@dataclass
class Config:
    """A collection of :class:`Profile` objects backed by a TOML file."""

    path: Path
    profiles: dict[str, Profile] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> "Config":
        path = Path(path).expanduser()
        config = cls(path=path)
        if not path.exists():
            return config
        try:
            with path.open("rb") as handle:
                raw = tomllib.load(handle)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(f"could not read {path}: {exc}") from exc

        profiles = raw.get("profiles", {})
        if not isinstance(profiles, dict):
            raise ConfigError(f"'profiles' in {path} must be a table")
        for name, data in profiles.items():
            if not isinstance(data, dict):
                raise ConfigError(f"profile {name!r} in {path} must be a table")
            config.profiles[name] = Profile.from_toml(name, data)
        return config

    def save(self) -> None:
        ensure_private_dir(self.path.parent)
        payload = {"profiles": {name: p.to_toml() for name, p in self.profiles.items()}}
        try:
            with self.path.open("wb") as handle:
                tomli_w.dump(payload, handle)
            os.chmod(self.path, 0o600)
        except OSError as exc:
            raise ConfigError(f"could not write {self.path}: {exc}") from exc

    def names(self) -> list[str]:
        return sorted(self.profiles)

    def get(self, name: str) -> Profile | None:
        return self.profiles.get(name)

    def add(self, profile: Profile) -> None:
        if not profile.name:
            raise ConfigError("profile name must not be empty")
        self.profiles[profile.name] = profile
        self.save()

    def update(self, profile: Profile) -> None:
        self.add(profile)

    def delete(self, name: str) -> None:
        self.profiles.pop(name, None)
        self.save()

    def as_dict(self) -> dict[str, object]:
        return {name: asdict(profile) for name, profile in self.profiles.items()}