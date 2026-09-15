import shutil

import pytest

from tuirsync.config import Profile
from tuirsync.ssh import Endpoint, TransferOptions, start_transfer

rsync = pytest.mark.skipif(shutil.which("rsync") is None, reason="rsync not installed")


@rsync
def test_local_dry_run(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "hello.txt").write_text("hi", encoding="utf-8")
    dst_dir = tmp_path / "dst"

    src = Endpoint(Profile("local", path=str(src_dir)), str(src_dir))
    dst = Endpoint(Profile("local", path=str(dst_dir)), str(dst_dir))
    transfer = start_transfer(src, dst, TransferOptions(dry_run=True), None)
    assert transfer.wait() == 0
    assert not dst_dir.exists()