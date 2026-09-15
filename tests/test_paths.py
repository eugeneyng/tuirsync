from pathlib import Path

from tuirsync import paths


def _use_tmp_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


def test_cli_path_wins(monkeypatch, tmp_path):
    _use_tmp_xdg(monkeypatch, tmp_path)
    monkeypatch.setenv("TUIRSYNC_CONFIG", str(tmp_path / "env.toml"))
    assert paths.resolve_config_path("/cli/x.toml") == Path("/cli/x.toml")


def test_env_over_pointer(monkeypatch, tmp_path):
    _use_tmp_xdg(monkeypatch, tmp_path)
    paths.save_pointer(tmp_path / "pointer.toml")
    monkeypatch.setenv("TUIRSYNC_CONFIG", str(tmp_path / "env.toml"))
    assert paths.resolve_config_path() == tmp_path / "env.toml"


def test_pointer_used_when_no_env(monkeypatch, tmp_path):
    _use_tmp_xdg(monkeypatch, tmp_path)
    target = tmp_path / "chosen.toml"
    paths.save_pointer(target)
    assert paths.resolve_config_path() == target


def test_none_when_nothing_set(monkeypatch, tmp_path):
    _use_tmp_xdg(monkeypatch, tmp_path)
    monkeypatch.delenv("TUIRSYNC_CONFIG", raising=False)
    assert paths.resolve_config_path() is None


def test_pointer_permissions(monkeypatch, tmp_path):
    import os
    import stat

    _use_tmp_xdg(monkeypatch, tmp_path)
    paths.save_pointer(tmp_path / "x.toml")
    mode = stat.S_IMODE(os.stat(paths.pointer_path()).st_mode)
    assert mode == 0o600


def test_default_config_path(monkeypatch, tmp_path):
    _use_tmp_xdg(monkeypatch, tmp_path)
    assert paths.default_config_path() == tmp_path / "config" / "tuirsync" / "config.toml"