import json

from tuirsync.config import Profile
from tuirsync.ssh import (
    Endpoint,
    TransferOptions,
    build_rsync_command,
    list_directory,
    parse_ls_output,
    parse_progress,
    run_command,
    ssh_env,
)
from tuirsync.ssh import _ssh_target
from tuirsync.ssh import test_connection as run_connection_test



def _remote(name="a", host="h1", user="u1", port=22, path="/src"):
    return Profile(name, host=host, user=user, port=port, path=path)


def test_command_remote_to_remote_defaults():
    src = Endpoint(_remote(path="/src"), "/src")
    dst = Endpoint(_remote(name="b", host="h2", user="u2", path="/dst"), "/dst")
    cmd = build_rsync_command(src, dst, TransferOptions())
    assert cmd[0] == "rsync"
    assert "-a" in cmd
    assert cmd[-3:] == ["--", "u1@h1:/src", "u2@h2:/dst"]


def test_command_uses_ssh_url_for_nonstandard_port():
    src = Endpoint(_remote(port=2222, path="/src"), "/src")
    dst = Endpoint(_remote(name="b", host="h2", user="u2", path="/dst"), "/dst")
    cmd = build_rsync_command(src, dst, TransferOptions())
    assert cmd[-3:] == ["--", "ssh://u1@h1:2222/src", "u2@h2:/dst"]


def test_command_local_endpoint_is_plain_path():
    src = Endpoint(Profile("local", path="/tmp/src"), "/tmp/src")
    dst = Endpoint(_remote(name="b", host="h2", user="u2", path="/dst"), "/dst")
    cmd = build_rsync_command(src, dst, TransferOptions())
    assert cmd[-3:] == ["--", "/tmp/src", "u2@h2:/dst"]


def test_command_options():
    src = Endpoint(_remote(path="/src"), "/src")
    dst = Endpoint(_remote(name="b", path="/dst"), "/dst")
    options = TransferOptions(
        archive=False,
        compress=True,
        delete=True,
        dry_run=True,
        excludes=["*.log", "cache/"],
        bwlimit="500",
    )
    cmd = build_rsync_command(src, dst, options)
    assert "-a" not in cmd
    assert "-z" in cmd
    assert "--delete" in cmd
    assert "-n" in cmd
    assert cmd.count("--exclude") == 2
    assert "--bwlimit" in cmd


def test_parse_ls_output_dirs_and_sort():
    output = "b_file.txt\nzdir/\nadir/\n.hidden\n"
    entries = parse_ls_output(output)
    assert [e.name for e in entries] == ["adir", "zdir", ".hidden", "b_file.txt"]
    assert entries[0].is_dir and entries[1].is_dir
    assert not entries[2].is_dir and not entries[3].is_dir


def test_parse_progress():
    assert parse_progress("  1,234  45%  12.3MB/s  0:00:01\r") == 45
    assert parse_progress("stuff\r  100% done") == 100
    assert parse_progress("no percentage here") is None
    assert parse_progress("999%") is None


def test_ssh_env_uses_askpass(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    env = ssh_env(config_path=tmp_path / "config.toml")
    assert env["SSH_ASKPASS_REQUIRE"] == "force"
    assert env["SSH_ASKPASS"].endswith("askpass")
    assert env["TUIRSYNC_CONFIG_PATH"] == str(tmp_path / "config.toml")


def test_ssh_env_inlines_profiles(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    remote = Profile("r", host="h", user="u", password="secret")
    local = Profile("l", host="", path="/tmp")
    env = ssh_env(config_path=None, profiles=[remote, local])
    assert json.loads(env["TUIRSYNC_ASKPASS_PROFILES"]) == [
        {"user": "u", "host": "h", "password": "secret"}
    ]


def test_ssh_env_no_profiles_key_when_empty(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    env = ssh_env(config_path=None)
    assert "TUIRSYNC_ASKPASS_PROFILES" not in env


def test_test_connection_forwards_unsaved_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    captured: dict[str, str] = {}

    class Result:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(command, **kwargs):
        captured.update(kwargs.get("env", {}))
        return Result()

    monkeypatch.setattr("tuirsync.ssh.subprocess.run", fake_run)
    profile = Profile("unsaved", host="example.com", user="eugene", password="secret")

    ok, _ = run_connection_test(profile, tmp_path / "config.toml")

    assert ok
    assert json.loads(captured["TUIRSYNC_ASKPASS_PROFILES"]) == [
        {"user": "eugene", "host": "example.com", "password": "secret"}
    ]


def _capture_run(monkeypatch, returncode=0, stdout="", stderr=""):
    captured: dict[str, list[str]] = {}

    class Result:
        pass

    def fake_run(command, **kwargs):
        captured["command"] = command
        result = Result()
        result.returncode = returncode
        result.stdout = stdout
        result.stderr = stderr
        return result

    monkeypatch.setattr("tuirsync.ssh.subprocess.run", fake_run)
    return captured


def test_ssh_target_uses_configured_user():
    assert _ssh_target(Profile("s", host="example.com", user="root")) == (
        "root@example.com"
    )


def test_ssh_target_falls_back_to_host_without_user():
    assert _ssh_target(Profile("s", host="example.com", user="")) == "example.com"


def test_connection_targets_configured_user(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    captured = _capture_run(monkeypatch)
    profile = Profile("s", host="example.com", user="root", password="secret")

    run_connection_test(profile, tmp_path / "config.toml")

    assert captured["command"][-2] == "root@example.com"
    assert captured["command"][-1] == "true"


def test_list_directory_targets_configured_user(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    captured = _capture_run(monkeypatch, stdout="file.txt\n")
    profile = Profile("s", host="example.com", user="root", password="secret")

    list_directory(profile, "/srv", tmp_path / "config.toml")

    assert captured["command"][-2] == "root@example.com"
    assert captured["command"][-1] == "ls -Ap -- /srv"


def test_run_command_local(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("data", encoding="utf-8")
    dst = tmp_path / "b.txt"

    code, _, _ = run_command(
        Profile("local", path=str(tmp_path)),
        ["cp", "-a", "--", str(src), str(dst)],
        None,
    )

    assert code == 0
    assert dst.read_text(encoding="utf-8") == "data"


def test_run_command_remote_builds_ssh(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    captured = _capture_run(monkeypatch)
    profile = Profile("s", host="example.com", user="root", password="secret")

    run_command(profile, ["rm", "-rf", "--", "/a b"], tmp_path / "config.toml")

    assert captured["command"][-2] == "root@example.com"
    assert captured["command"][-1] == "rm -rf -- '/a b'"