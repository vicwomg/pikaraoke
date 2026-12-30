"""Personal playlist operations against a real, isolated SQLite database."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from pikaraoke.lib.db_backup import build_dump, restore_dump
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.playlist_manager import PlaylistManager


@pytest.fixture
def manager():
    db = KaraokeDatabase(":memory:")
    db.execute("INSERT INTO singers(name) VALUES ('Josh'), ('Alex')")
    for i in range(1, 5):
        db.execute("INSERT INTO songs(file_path, format) VALUES (?, 'mp4')", (f"{i}.mp4",))
    yield PlaylistManager(db)
    db.close()


@pytest.fixture
def playlist(manager):
    pid = manager.create_playlist(1, "Party")
    for song in (3, 1, 2):
        assert manager.add_song(pid, 1, song)
    return pid


def test_personal_lists(manager):
    pid = manager.create_playlist(1, "  Party ")
    assert manager.get_playlist(pid, 1)["name"] == "Party"
    assert manager.get_songs(pid, 1) == []
    manager.create_playlist(2, "party")
    with pytest.raises(sqlite3.IntegrityError):
        manager.create_playlist(1, "PARTY")
    assert manager.rename_playlist(pid, 1, " Set ")
    assert manager.get_playlists(1)[0]["name"] == "Set"
    assert manager.delete_playlist(pid, 1)
    assert manager.get_playlists(1) == []
    assert len(manager.get_playlists(2)) == 1


@pytest.mark.parametrize("name", ["   ", "x" * 101])
def test_bad_name(manager, playlist, name):
    with pytest.raises(ValueError):
        manager.create_playlist(1, name)
    with pytest.raises(ValueError):
        manager.rename_playlist(playlist, 1, name)


def test_private(manager, playlist):
    assert manager.get_playlist(playlist, 2) is None
    assert manager.get_songs(playlist, 2) is None
    assert manager.get_playlists(2) == []
    assert not manager.add_song(playlist, 2, 4)
    assert not manager.remove_song(playlist, 2, 1)
    assert not manager.reorder_songs(playlist, 2, [1, 2, 3])
    assert not manager.rename_playlist(playlist, 2, "Taken")
    assert not manager.delete_playlist(playlist, 2)
    assert [s["song_id"] for s in manager.get_songs(playlist, 1)] == [3, 1, 2]


def test_library_entries(manager, playlist):
    assert not manager.add_song(playlist, 1, 3)
    assert not manager.add_song(playlist, 1, 999)
    assert not manager.remove_song(playlist, 1, 4)
    assert manager.get_playlists(1)[0]["song_count"] == 3
    other = manager.create_playlist(1, "Other")
    assert manager.add_song(other, 1, 1)
    assert manager.remove_song(playlist, 1, 2)
    assert manager.get_songs(other, 1)[0]["file_path"] == "1.mp4"
    assert manager.add_song(playlist, 1, 4)
    rows = manager.get_songs(playlist, 1)
    assert [(r["position"], r["song_id"]) for r in rows] == [(0, 3), (1, 2), (2, 4)]


def test_reorder_and_restore(manager, playlist):
    assert manager.reorder_songs(playlist, 1, [3, 2, 1])
    expected = manager.get_songs(playlist, 1)
    assert [r["song_id"] for r in expected] == [2, 1, 3]
    dump = build_dump(manager.db)
    assert manager.delete_playlist(playlist, 1)
    assert not manager.db.query("SELECT * FROM playlist_songs")
    assert len(manager.db.query("SELECT * FROM songs")) == 4
    restore_dump(manager.db, dump)
    assert manager.get_songs(playlist, 1) == expected


@pytest.mark.parametrize("order", [[1, 1, 2], [1, 2], [1, 2, 4], [1, 2, 3, 4], [True, 2, 3]])
def test_reject_invalid_order(manager, playlist, order):
    before = manager.get_songs(playlist, 1)
    with pytest.raises(ValueError):
        manager.reorder_songs(playlist, 1, order)
    assert manager.get_songs(playlist, 1) == before


def test_rollback(manager, playlist):
    before = manager.get_songs(playlist, 1)
    manager.db.execute("""
        CREATE TRIGGER fail_edit BEFORE UPDATE OF position ON playlist_songs
        WHEN NEW.position = 1 BEGIN SELECT RAISE(ABORT, 'test rollback'); END
    """)
    with pytest.raises(sqlite3.IntegrityError):
        manager.remove_song(playlist, 1, 3)
    assert manager.get_songs(playlist, 1) == before


def test_simultaneous_appends(manager):
    pid = manager.create_playlist(1, "Race")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda song: manager.add_song(pid, 1, song), [1, 2, 3, 4] * 3))
    assert sum(results) == 4
    assert [r["position"] for r in manager.get_songs(pid, 1)] == list(range(4))


def test_v5_upgrade_preserves_existing_library(tmp_path):
    path = str(tmp_path / "library.db")
    db = KaraokeDatabase(path)
    db.execute("INSERT INTO singers(name) VALUES ('Josh')")
    db.execute("INSERT INTO songs(file_path, format) VALUES ('old.mp4', 'mp4')")
    for table in ("playlist_songs", "playlists"):
        db.execute(f"DROP TABLE {table}")
    db.execute("PRAGMA user_version = 5")
    db.close()

    db = KaraokeDatabase(path)
    try:
        assert db.query("PRAGMA user_version")[0][0] == 7
        manager = PlaylistManager(db)
        pid = manager.create_playlist(1, "First")
        assert manager.add_song(pid, 1, 1)
        assert manager.get_songs(pid, 1)[0]["file_path"] == "old.mp4"
        assert not db.query("PRAGMA foreign_key_check")
    finally:
        db.close()


def test_single_song_removal_and_library_deletion(manager, playlist):
    manager.db.execute("DELETE FROM songs WHERE id = 1")
    assert manager.reorder_songs(playlist, 1, [3, 1])
    assert manager.remove_song(playlist, 1, 3)
    assert manager.remove_song(playlist, 1, 1)
    assert manager.get_songs(playlist, 1) == []
    assert manager.reorder_songs(playlist, 1, [])


def test_v6_upgrade(tmp_path):
    path = str(tmp_path / "library.db")
    db = KaraokeDatabase(path)
    db.execute("INSERT INTO singers(name) VALUES ('Josh')")
    db.execute("INSERT INTO songs(file_path, format) VALUES ('old.mp4','mp4')")
    pid = PlaylistManager(db).create_playlist(1, "Party")
    db.execute("DROP TABLE playlist_songs")
    db.execute("CREATE TABLE playlist_members(playlist_id, singer_id)")
    db.execute("CREATE TABLE playlist_songs(playlist_id,song_id,position,added_at,added_by)")
    db.execute("INSERT INTO playlist_songs VALUES (?,1,0,123,1)", (pid,))
    db.execute("PRAGMA user_version=6")
    db.close()
    db = KaraokeDatabase(path)
    try:
        assert PlaylistManager(db).get_songs(pid, 1)[0]["file_path"] == "old.mp4"
        assert not db.query("SELECT name FROM sqlite_master WHERE name='playlist_members'")
        assert not db.query("PRAGMA foreign_key_check")
    finally:
        db.close()
