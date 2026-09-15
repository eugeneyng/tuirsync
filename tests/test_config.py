import os
import stat

import pytest

from tuirsync.config import Config, ConfigError, Profile


def test_profile_roundtrip(tmp_path):
    path = tmp_path / "config.toml"
    config = Config(path)
    config.add(Profile("srv", host="example.com", user="eugene", port=2222, password="pw", path="/srv"))
    config.add(Profile("local", path="/home/eugene"))

    loaded = Config.load(path)
    assert loaded.names() == ["local", "srv"]

    srv = loaded.get("srv")
    assert srv is not None
    assert (srv.host, srv.user, srv.port, srv.password, srv.path) == (
        "example.com",
        "eugene",
        2222,
        "pw",
        "/srv",
    )
    assert not srv.is_local

    local = loaded.get("local")
    assert local is not None and local.is_local
    assert local.label() == "local:/home/eugene"


def test_defaults_for_missing_fields(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[profiles.a]\nhost = "h"\n', encoding="utf-8")
    profile = Config.load(path).get("a")
    assert profile is not None
    assert profile.port == 22
    assert profile.path == "/"
    assert profile.user == ""


def test_permissions(tmp_path):
    path = tmp_path / "nested" / "config.toml"
    Config(path).save()
    assert stat.S_IMODE(os.stat(tmp_path / "nested").st_mode) == 0o700
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_missing_file_is_empty(tmp_path):
    config = Config.load(tmp_path / "nope.toml")
    assert config.names() == []


def test_invalid_toml_raises(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("this is not = = toml", encoding="utf-8")
    with pytest.raises(ConfigError):
        Config.load(path)


def test_delete(tmp_path):
    config = Config(tmp_path / "config.toml")
    config.add(Profile("a"))
    config.add(Profile("b"))
    config.delete("a")
    assert config.names() == ["b"]
    assert Config.load(config.path).names() == ["b"]


def test_add_requires_name(tmp_path):
    with pytest.raises(ConfigError):
        Config(tmp_path / "config.toml").add(Profile(""))


def test_dotted_profile_name_roundtrip(tmp_path):
    path = tmp_path / "config.toml"
    config = Config(path)
    config.add(Profile("eunas.local", host="h", user="u", password="p"))
    assert Config.load(path).names() == ["eunas.local"]

    config.delete("eunas.local")
    assert Config.load(path).names() == []