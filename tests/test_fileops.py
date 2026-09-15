from tuirsync.config import Profile
from tuirsync.fileops import (
    copy_command,
    delete_command,
    is_protected,
    move_command,
    parent_path,
    paste_destination,
)


def test_command_builders():
    assert copy_command("/a/b", "/c/b") == ["cp", "-a", "--", "/a/b", "/c/b"]
    assert move_command("/a/b", "/c/b") == ["mv", "--", "/a/b", "/c/b"]
    assert delete_command("/a/b") == ["rm", "-rf", "--", "/a/b"]


def test_paste_destination():
    assert paste_destination("/a/b/file.txt", "/dest") == "/dest/file.txt"
    assert paste_destination("/a/b/dir/", "/dest") == "/dest/dir"


def test_parent_path():
    assert parent_path("/a/b/file.txt") == "/a/b"
    assert parent_path("/a/b") == "/a"
    assert parent_path("/") == "/"


def test_is_protected():
    profile = Profile("s", host="h", user="u", path="/home/user")
    assert is_protected("/", profile)
    assert is_protected("", profile)
    assert is_protected("/home/user", profile)
    assert is_protected("/home/user/", profile)
    assert not is_protected("/home/user/file.txt", profile)
    assert not is_protected("/etc/hosts", profile)
