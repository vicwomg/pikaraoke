"""Download admission, persistence and eviction without network access."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from types import SimpleNamespace

import pytest

from pikaraoke.lib.download_cache import CacheFull, DownloadCache
from pikaraoke.lib.download_manager import DownloadManager
from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.playlist_manager import PlaylistManager
from pikaraoke.lib.song_manager import SongManager


@pytest.fixture
def cache(tmp_path):
    db = KaraokeDatabase(":memory:")
    songs = SongManager(str(tmp_path), db, EventSystem())
    yield DownloadCache(db, songs, lambda path: False, Lock(), limit=20)
    db.close()


def install(cache, key, size=10):
    with TemporaryDirectory(dir=cache.root, prefix=".pika-stage-") as folder:
        file = Path(folder, f"{key}---{key * 11}.mp4")
        file.write_bytes(b"x" * size)
        path = cache.install(folder, str(file), key * 11)
        cache.library.songs.add(path)
        return Path(path)


def test_lru_and_recovery(cache):
    cache.db.execute("INSERT INTO singers(name) VALUES ('Josh')")
    manager = PlaylistManager(cache.db)
    pid = manager.create_playlist(1, "Party")
    a, b = install(cache, "a"), install(cache, "b")
    assert manager.add_song(pid, 1, cache.db.get_song_identity(str(b))[0])
    cache.played(cache.db.get_song_identity(str(a))[0])
    install(cache, "c")
    assert a.exists() and not b.exists()
    entry = manager.get_songs(pid, 1)[0]
    assert entry["file_path"] is None
    install(cache, "b")
    restored = manager.get_songs(pid, 1)[0]
    assert restored["entry_id"] == entry["entry_id"]
    assert restored["file_path"] == str(b)
    assert cache._usage() == 20


def test_protection(cache):
    a, b = install(cache, "a"), install(cache, "b")
    cache.in_use = lambda path: path == str(a)
    with pytest.raises(CacheFull):
        install(cache, "c", 11)
    assert a.exists() and b.exists()
    install(cache, "c")
    assert a.exists() and not b.exists()


def test_modified_and_manual_files(cache):
    a = install(cache, "a")
    a.write_bytes(b"changed")
    manual = cache.root / "private.mp4"
    manual.write_bytes(b"x" * 10)
    with pytest.raises(CacheFull):
        install(cache, "c")
    assert a.read_bytes() == b"changed" and manual.exists()


def test_worker_stages_and_reuses(cache, monkeypatch):
    worker = DownloadManager(
        EventSystem(),
        SimpleNamespace(get_or_default={}.get),
        cache.library,
        None,
        str(cache.root),
        cache=cache,
    )

    def fake(cmd):
        path = (
            Path(next(part for part in cmd if "%(title)s" in part)).parent / "A---abcdefghijk.mp4"
        )
        path.write_bytes(b"test")
        return 0, "", str(path)

    monkeypatch.setattr(worker, "_run_ytdl", fake)
    url = "https://www.youtube.com/watch?v=abcdefghijk"
    result = worker._fetch(url)
    assert Path(result[2]).parent == cache.root
    assert not list(cache.root.glob(".pika-stage-*"))
    monkeypatch.setattr(worker, "_run_ytdl", lambda cmd: pytest.fail("duplicate download"))
    assert worker._fetch(url) == result
