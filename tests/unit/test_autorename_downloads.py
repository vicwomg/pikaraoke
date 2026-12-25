"""Unit tests for the post-download auto-rename."""

import os
from unittest.mock import MagicMock, patch

import pytest

from pikaraoke.lib.karaoke_database import MetadataStatus
from pikaraoke.lib.library_scanner import build_song_record
from pikaraoke.lib.metadata_providers import CONFIRMED_SCORE, confident_rename
from pikaraoke.lib.song_manager import SongManager


def _suggestion(display, score):
    return {"display": display, "score": score, "artist": "", "title": ""}


class TestConfidentRename:
    """The pure decision: given suggest_metadata output, what name (if any) to apply."""

    def test_none_when_no_suggestions(self):
        assert confident_rename("Whatever", []) is None

    def test_renames_on_a_confirmed_match(self):
        suggestions = [_suggestion("Beyoncé - Halo", CONFIRMED_SCORE)]
        assert confident_rename("KARAOKE Halo Beyonce", suggestions) == "Beyoncé - Halo"

    def test_none_below_the_confirmed_band(self):
        suggestions = [_suggestion("Beyoncé - Halo", CONFIRMED_SCORE - 1)]
        assert confident_rename("KARAOKE Halo Beyonce", suggestions) is None

    def test_none_when_already_named_the_proposal(self):
        # A score of 100 means the name on disk already is the proposal.
        assert confident_rename("Beyoncé - Halo", [_suggestion("Beyoncé - Halo", 100)]) is None

    def test_reads_only_the_top_suggestion(self):
        suggestions = [
            _suggestion("Beyoncé - Halo", CONFIRMED_SCORE),
            _suggestion("Wrong Song", 100),
        ]
        assert confident_rename("x", suggestions) == "Beyoncé - Halo"


@pytest.fixture
def karaoke_with_real_songs(mock_karaoke, tmp_path):
    """mock_karaoke with a real SongManager over a temp download directory.

    The apply step touches disk and the database, so the rename path cannot be
    exercised against the mock SongManager, which does neither.
    """
    songs_dir = tmp_path / "songs"
    songs_dir.mkdir()
    mock_karaoke.song_manager = SongManager(str(songs_dir), mock_karaoke.db, mock_karaoke.events)
    mock_karaoke.download_path = str(songs_dir)
    return mock_karaoke, songs_dir


def _add_song(k, songs_dir, name):
    """Create a real file and register it in the database and song list."""
    path = str(songs_dir / name)
    with open(path, "wb") as f:
        f.write(b"\x00")
    k.db.insert_songs([build_song_record(path)])
    k.song_manager.songs.add_if_valid(path)
    return path


class TestApplySuggestedRename:
    def test_keeps_the_youtube_id_and_stamps_the_status(self, karaoke_with_real_songs):
        k, songs_dir = karaoke_with_real_songs
        src = _add_song(k, songs_dir, "KARAOKE Halo Beyonce---dQw4w9WgXcQ.mp4")

        new_path = k.apply_suggested_rename(src, "Beyoncé - Halo", MetadataStatus.AUTOMATIC)

        assert os.path.basename(new_path) == "Beyoncé - Halo---dQw4w9WgXcQ.mp4"
        assert os.path.isfile(new_path)
        assert not os.path.exists(src)
        row = k.db.query("SELECT metadata_status FROM songs WHERE file_path = ?", (new_path,))
        assert row[0][0] == MetadataStatus.AUTOMATIC


class TestAutorenameDownload:
    def _enable(self, k):
        k.preferences.set("enable_autorename_downloads", True)

    def test_off_by_default_leaves_the_file_and_skips_the_lookup(self, karaoke_with_real_songs):
        k, songs_dir = karaoke_with_real_songs
        src = _add_song(k, songs_dir, "KARAOKE Halo Beyonce---dQw4w9WgXcQ.mp4")
        with patch("pikaraoke.karaoke.suggest_metadata") as suggest:
            assert k._autorename_download(src) == src
            suggest.assert_not_called()

    def test_renames_on_a_confident_match(self, karaoke_with_real_songs):
        k, songs_dir = karaoke_with_real_songs
        self._enable(k)
        src = _add_song(k, songs_dir, "KARAOKE Halo Beyonce---dQw4w9WgXcQ.mp4")
        with patch(
            "pikaraoke.karaoke.suggest_metadata", return_value=[_suggestion("Beyoncé - Halo", 98)]
        ):
            new_path = k._autorename_download(src)
        assert os.path.basename(new_path) == "Beyoncé - Halo---dQw4w9WgXcQ.mp4"
        assert os.path.isfile(new_path)

    def test_keeps_the_name_below_the_confirmed_band(self, karaoke_with_real_songs):
        k, songs_dir = karaoke_with_real_songs
        self._enable(k)
        src = _add_song(k, songs_dir, "KARAOKE Halo Beyonce---dQw4w9WgXcQ.mp4")
        with patch(
            "pikaraoke.karaoke.suggest_metadata",
            return_value=[_suggestion("Beyoncé - Halo", CONFIRMED_SCORE - 1)],
        ):
            assert k._autorename_download(src) == src
        assert os.path.isfile(src)

    def test_announces_the_renamed_path_to_browsers(self, karaoke_with_real_songs):
        k, songs_dir = karaoke_with_real_songs
        self._enable(k)
        src = str(songs_dir / "KARAOKE Halo Beyonce---dQw4w9WgXcQ.mp4")
        with open(src, "wb") as f:
            f.write(b"\x00")
        k.socketio = MagicMock()
        with (
            patch("pikaraoke.lib.song_manager.get_media_duration", return_value=None),
            patch(
                "pikaraoke.karaoke.suggest_metadata",
                return_value=[_suggestion("Beyoncé - Halo", 98)],
            ),
        ):
            k.register_downloaded_song(src, "dQw4w9WgXcQ")

        # The browser builds its "Add to queue" link from the announced path, so
        # it must be the renamed file, not the one yt-dlp wrote.
        payload = k.socketio.emit.call_args.args[1]
        assert os.path.basename(payload["path"]) == "Beyoncé - Halo---dQw4w9WgXcQ.mp4"
