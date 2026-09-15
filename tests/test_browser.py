import os

from tuirsync.browser import join_path
from tuirsync.config import Profile
from tuirsync.ssh import list_directory


def test_join_path():
    assert join_path("/home/user", "docs") == "/home/user/docs"
    assert join_path("/", "docs") == "/docs"
    assert join_path("/home/user/", "docs") == "/home/user/docs"


def test_list_local_directory(tmp_path):
    (tmp_path / "subdir").mkdir()
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")

    entries = list_directory(Profile("local", path=str(tmp_path)), str(tmp_path), None)
    names = [e.name for e in entries]
    assert names == ["subdir", "file.txt"]
    assert entries[0].is_dir
    assert not entries[1].is_dir
    assert os.path.isdir(tmp_path / entries[0].name)