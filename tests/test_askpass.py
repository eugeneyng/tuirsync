from tuirsync.askpass import (
    load_profiles,
    lookup_password,
    parse_prompt,
    profiles_from_env,
)


def test_parse_prompt_common_formats():
    assert parse_prompt("eugene@example.com's password:") == ("eugene", "example.com")
    assert parse_prompt("eugene@example.com password:") == ("eugene", "example.com")
    assert parse_prompt("(eugene@example.com) Password:") == ("eugene", "example.com")
    assert parse_prompt("Password for eugene@example.com:") == ("eugene", "example.com")


def test_parse_prompt_host_only():
    _, host = parse_prompt("Password for myserver:")
    assert host == "myserver"


def test_lookup_password_by_user_and_host():
    profiles = [
        {"host": "h1", "user": "a", "password": "pw-a"},
        {"host": "h2", "user": "b", "password": "pw-b"},
    ]
    assert lookup_password(profiles, "b", "h2") == "pw-b"
    assert lookup_password(profiles, None, "h1") == "pw-a"
    assert lookup_password(profiles, "a", "h2") == ""


def test_load_profiles_from_toml(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[profiles.srv]\nhost = "h"\nuser = "u"\npassword = "p"\n',
        encoding="utf-8",
    )
    profiles = load_profiles(path)
    assert len(profiles) == 1
    assert lookup_password(profiles, "u", "h") == "p"


def test_load_profiles_missing_file(tmp_path):
    assert load_profiles(tmp_path / "nope.toml") == []


def test_profiles_from_env_parses_json():
    env = {
        "TUIRSYNC_ASKPASS_PROFILES": (
            '[{"host": "h", "user": "u", "password": "p"}]'
        )
    }
    assert profiles_from_env(env) == [{"host": "h", "user": "u", "password": "p"}]


def test_profiles_from_env_tolerates_bad_input():
    assert profiles_from_env({}) == []
    assert profiles_from_env({"TUIRSYNC_ASKPASS_PROFILES": "not json"}) == []
    assert profiles_from_env({"TUIRSYNC_ASKPASS_PROFILES": '{"a": 1}'}) == []


def test_env_profiles_are_used_for_unsaved_connection(tmp_path):
    # No config file entry exists; the inline env profile must satisfy the lookup.
    path = tmp_path / "config.toml"
    path.write_text("[profiles]\n", encoding="utf-8")
    env_profiles = profiles_from_env(
        {"TUIRSYNC_ASKPASS_PROFILES": '[{"host": "h", "user": "u", "password": "pw"}]'}
    )
    combined = env_profiles + load_profiles(path)
    assert lookup_password(combined, "u", "h") == "pw"


def test_env_profiles_take_priority_over_file(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[profiles.x]\nhost = "h"\nuser = "u"\npassword = "old"\n', encoding="utf-8"
    )
    env_profiles = profiles_from_env(
        {"TUIRSYNC_ASKPASS_PROFILES": '[{"host": "h", "user": "u", "password": "new"}]'}
    )
    combined = env_profiles + load_profiles(path)
    assert lookup_password(combined, "u", "h") == "new"