"""Unit tests for playback_controller module."""

from unittest.mock import MagicMock, patch

import pytest

from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.playback_controller import (
    OVERRUN_MARGIN_S,
    START_WATCHDOG_HARD_S,
    START_WATCHDOG_STALL_S,
    PlaybackController,
    PlaybackResult,
)
from pikaraoke.lib.preference_manager import PreferenceManager

# Stream uids are hashes of the file path and a timestamp, so playback ids
# look like these rather than small integers.
PLAYBACK_UID = "17264398115502847361"
PREVIOUS_UID = "4820159763348201975"


@pytest.fixture
def test_prefs():
    """Create a PreferenceManager for testing."""
    return PreferenceManager("/nonexistent/test_config.ini")


class TestPlaybackResult:
    """Tests for PlaybackResult dataclass."""

    def test_success_result(self):
        """Test successful playback result."""
        result = PlaybackResult(
            success=True,
            stream_url="/stream/123.m3u8",
            subtitle_url="/subtitle/123",
            duration=180,
        )

        assert result.success is True
        assert result.stream_url == "/stream/123.m3u8"
        assert result.subtitle_url == "/subtitle/123"
        assert result.duration == 180
        assert result.error is None

    def test_failure_result(self):
        """Test failed playback result."""
        result = PlaybackResult(success=False, error="File not found")

        assert result.success is False
        assert result.error == "File not found"
        assert result.stream_url is None
        assert result.subtitle_url is None
        assert result.duration is None


class TestPlaybackControllerInit:
    """Tests for PlaybackController initialization."""

    def test_init_sets_attributes(self, test_prefs):
        """Test that init sets expected attributes."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)

        assert pc.preferences == test_prefs
        assert pc.events == events
        assert pc.filename_from_path == filename_fn
        assert pc.now_playing is None
        assert pc.now_playing_filename is None
        assert pc.now_playing_user is None
        assert pc.is_paused is True
        assert pc.is_playing is False


class TestPlaybackControllerPlayFile:
    """Tests for PlaybackController.play_file method."""

    @patch("pikaraoke.lib.playback_controller.os.path.isfile", return_value=True)
    @patch("pikaraoke.lib.playback_controller.time.sleep")
    def test_play_file_success(self, mock_sleep, mock_isfile, test_prefs):
        """Test successful playback."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: "Test Song"

        pc = PlaybackController(test_prefs, events, filename_fn)

        # Mock StreamManager.play_file to return success
        mock_result = PlaybackResult(
            success=True,
            stream_url=f"/stream/{PLAYBACK_UID}.m3u8",
            stream_uid=PLAYBACK_UID,
            subtitle_url=None,
            duration=180,
        )
        pc.stream_manager.play_file = MagicMock(return_value=mock_result)

        # Simulate client connecting
        pc.is_playing = True

        result = pc.play_file("/songs/test.mp4", "TestUser", semitones=2)

        assert result.success is True
        assert pc.playback_id == PLAYBACK_UID
        assert pc.now_playing == "Test Song"
        assert pc.now_playing_filename == "/songs/test.mp4"
        assert pc.now_playing_user == "TestUser"
        assert pc.now_playing_transpose == 2
        assert pc.now_playing_duration == 180
        assert pc.is_paused is False

    @patch("pikaraoke.lib.playback_controller.time.monotonic")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    @patch("pikaraoke.lib.playback_controller.os.path.isfile", return_value=True)
    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("flask_babel._", side_effect=lambda x: x)
    def test_play_file_timeout(
        self, mock_gettext, mock_sleep, mock_isfile, mock_delete, mock_monotonic, test_prefs
    ):
        """Test playback timeout when the client never confirms a start."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: "Test Song"

        pc = PlaybackController(test_prefs, events, filename_fn)

        # Mock StreamManager.play_file to return success
        mock_result = PlaybackResult(
            success=True,
            stream_url="/stream/123.m3u8",
            subtitle_url=None,
            duration=180,
        )
        pc.stream_manager.play_file = MagicMock(return_value=mock_result)
        pc.stream_manager.kill_ffmpeg = MagicMock()
        pc.stream_manager.transcode_progress = MagicMock(return_value=None)

        # The clock advances 1s per read so the start watchdog's stall cap is hit
        # in a bounded number of loop iterations rather than real time.
        clock = iter(range(0, 1000))
        mock_monotonic.side_effect = lambda: next(clock)

        # Client never connects (is_playing stays False)
        result = pc.play_file("/songs/test.mp4", "TestUser", semitones=0)

        assert result.success is False
        assert result.error is not None

    @patch("pikaraoke.lib.playback_controller.os.path.isfile", return_value=True)
    def test_play_file_stream_failure(self, mock_isfile, test_prefs):
        """Test playback when stream setup fails."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: "Test Song"

        pc = PlaybackController(test_prefs, events, filename_fn)

        # Mock StreamManager.play_file to return failure
        mock_result = PlaybackResult(success=False, error="Stream error")
        pc.stream_manager.play_file = MagicMock(return_value=mock_result)

        result = pc.play_file("/songs/test.mp4", "TestUser")

        assert result.success is False
        assert result.error == "Stream error"


class TestPlaybackControllerClaim:
    """The claim is what a rename request consults, so it must outlast no window."""

    @patch("pikaraoke.lib.playback_controller.os.path.isfile", return_value=True)
    @patch("pikaraoke.lib.playback_controller.time.sleep")
    def test_claims_before_delegating_to_the_stream(self, mock_sleep, mock_isfile, test_prefs):
        """play_file sleeps through transcoding, and gevent serves renames meanwhile."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        claimed = []
        pc.stream_manager.play_file = MagicMock(
            side_effect=lambda *a: claimed.append(pc.now_playing_filename)
            or PlaybackResult(success=True, stream_url="/s.m3u8", duration=1)
        )
        pc.is_playing = True

        pc.play_file("/songs/test.mp4", "TestUser")

        assert claimed == ["/songs/test.mp4"]

    @patch("pikaraoke.lib.playback_controller.os.path.isfile", return_value=True)
    def test_a_failed_stream_releases_the_claim(self, mock_isfile, test_prefs):
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.stream_manager.play_file = MagicMock(
            return_value=PlaybackResult(success=False, error="Stream error")
        )

        pc.play_file("/songs/test.mp4", "TestUser")

        assert pc.now_playing_filename is None

    @patch("flask_babel._", side_effect=lambda x: x)
    def test_a_missing_file_releases_the_run_loops_claim(self, mock_gettext, test_prefs):
        """The run loop claims before calling in, so this path has one to release."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.claim("/nonexistent/song.mp4")

        pc.play_file("/nonexistent/song.mp4", "TestUser")

        assert pc.now_playing_filename is None


class TestPlaybackControllerMissingFile:
    """Tests for file-existence guard in play_file."""

    @patch("flask_babel._", side_effect=lambda x: x)
    def test_returns_error_for_nonexistent_file(self, mock_gettext, test_prefs):
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.stream_manager.play_file = MagicMock()

        result = pc.play_file("/nonexistent/song.mp4", "TestUser")

        assert result.success is False
        assert "not found" in result.error
        pc.stream_manager.play_file.assert_not_called()

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    def test_existing_file_proceeds_normally(self, mock_sleep, test_prefs, tmp_path):
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: "Test Song"

        pc = PlaybackController(test_prefs, events, filename_fn)

        song = tmp_path / "song.mp4"
        song.write_text("fake")

        mock_result = PlaybackResult(success=True, stream_url="/stream/123.m3u8", duration=180)
        pc.stream_manager.play_file = MagicMock(return_value=mock_result)
        pc.is_playing = True

        result = pc.play_file(str(song), "TestUser")

        assert result.success is True
        pc.stream_manager.play_file.assert_called_once()


class TestPlaybackControllerStartSong:
    """Tests for PlaybackController.start_song method."""

    def test_start_song_sets_playing(self, test_prefs):
        """Test that start_song sets is_playing to True."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID

        pc.start_song(PLAYBACK_UID)

        assert pc.is_playing is True

    def test_start_song_ignored_when_no_song_loaded(self, test_prefs):
        """A player reporting a start after the song ended must not wedge the run loop."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)

        pc.start_song(PREVIOUS_UID)

        assert pc.is_playing is False

    def test_start_song_ignores_stale_playback_id(self, test_prefs):
        """A start reported for the previous song must not mark the new one playing."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID

        pc.start_song(PREVIOUS_UID)

        assert pc.is_playing is False

    def test_start_song_ignores_unidentified_report(self, test_prefs):
        """A splash left open across an upgrade names no playback and is dropped."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID

        pc.start_song(None)

        assert pc.is_playing is False


class TestPlaybackControllerEndSong:
    """Tests for PlaybackController.end_song method."""

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    def test_end_song_cleans_up(self, mock_delete, mock_sleep, test_prefs):
        """Test that end_song cleans up resources."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID
        pc.is_playing = True
        pc.stream_manager.kill_ffmpeg = MagicMock()

        # Track emitted events
        emitted_reasons = []
        events.on("song_ended", lambda reason=None, sung=False: emitted_reasons.append(reason))

        pc.end_song(None, PLAYBACK_UID)

        assert pc.is_playing is False
        assert pc.now_playing is None
        pc.stream_manager.kill_ffmpeg.assert_called_once()
        # Only the ended stream's files are removed, not the whole directory.
        mock_delete.assert_called_once_with(PLAYBACK_UID)
        mock_sleep.assert_called_once()
        assert emitted_reasons == [None]

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    def test_end_song_emits_reason(self, mock_delete, mock_sleep, test_prefs):
        """The end reason reaches listeners; play history derives 'completed' from it."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.playback_id = PLAYBACK_UID
        pc.stream_manager.kill_ffmpeg = MagicMock()

        emitted_reasons = []
        events.on("song_ended", lambda reason=None, sung=False: emitted_reasons.append(reason))

        pc.end_song("complete", PLAYBACK_UID)

        assert emitted_reasons == ["complete"]

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    @pytest.mark.parametrize(
        "position, duration, expected_sung",
        [
            (180, 200, True),  # 90%, past the 75% threshold
            (150, 200, True),  # exactly 75%
            (100, 200, False),  # 50%, short of it
            (None, 200, False),  # no position report
            (180, None, False),  # no duration
        ],
    )
    def test_end_song_reports_whether_the_song_was_sung(
        self, mock_delete, mock_sleep, test_prefs, position, duration, expected_sung
    ):
        """A skip past the threshold is sung; short of it, or with no position
        or duration to judge by, it is not."""
        events = EventSystem()
        pc = PlaybackController(test_prefs, events, lambda x, remove_youtube_id=True: x)
        pc.playback_id = PLAYBACK_UID
        pc.now_playing_position = position
        pc.now_playing_duration = duration
        pc.stream_manager.kill_ffmpeg = MagicMock()

        sung_flags = []
        events.on("song_ended", lambda reason=None, sung=False: sung_flags.append(sung))

        pc.end_song("skip", PLAYBACK_UID)

        assert sung_flags == [expected_sung]

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    def test_end_song_ignores_stale_playback_id(self, mock_delete, mock_sleep, test_prefs):
        """A player ending the previous song must not tear down its successor."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Second Song"
        pc.playback_id = PLAYBACK_UID
        pc.is_playing = True
        pc.stream_manager.kill_ffmpeg = MagicMock()

        pc.end_song("complete", PREVIOUS_UID)

        assert pc.is_playing is True
        assert pc.now_playing == "Second Song"
        pc.stream_manager.kill_ffmpeg.assert_not_called()
        mock_delete.assert_not_called()

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    def test_end_song_is_idempotent(self, mock_delete, mock_sleep, test_prefs):
        """A second end for an already-ended song is a no-op, not another teardown."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID
        pc.is_playing = True
        pc.stream_manager.kill_ffmpeg = MagicMock()

        pc.end_song("complete", PLAYBACK_UID)
        pc.end_song("complete", PLAYBACK_UID)

        pc.stream_manager.kill_ffmpeg.assert_called_once()
        mock_delete.assert_called_once()


class TestPlaybackControllerSkip:
    """Tests for PlaybackController.skip method."""

    @patch("pikaraoke.lib.playback_controller.time.sleep")
    @patch("pikaraoke.lib.playback_controller.delete_stream_files")
    @patch("flask_babel._", side_effect=lambda x: x)
    def test_skip_when_playing(self, mock_gettext, mock_delete, mock_sleep, test_prefs):
        """Test skip when a song is playing."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID
        pc.is_playing = True
        pc.stream_manager.kill_ffmpeg = MagicMock()

        result = pc.skip(log_action=True)

        assert result is True
        assert pc.is_playing is False

    def test_skip_when_not_playing(self, test_prefs):
        """Test skip when nothing is playing."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)

        result = pc.skip()

        assert result is False


class TestPlaybackControllerPause:
    """Tests for PlaybackController.pause method."""

    @patch("flask_babel._", side_effect=lambda x: x)
    def test_pause_when_playing(self, mock_gettext, test_prefs):
        """Test pause toggles pause state."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.is_playing = True
        pc.is_paused = False

        result = pc.pause()

        assert result is True
        assert pc.is_paused is True

        # Pause again (unpause)
        result = pc.pause()

        assert result is True
        assert pc.is_paused is False

    def test_pause_when_not_playing(self, test_prefs):
        """Test pause when nothing is playing."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)

        result = pc.pause()

        assert result is False


@patch("pikaraoke.lib.playback_controller.time.sleep")
@patch("pikaraoke.lib.playback_controller.delete_stream_files")
@patch("pikaraoke.lib.playback_controller.time.monotonic")
class TestPlaybackControllerDeadline:
    """The server ends a song no player reported ending, once it has overrun."""

    DURATION = 200

    def _playing(self, test_prefs, mock_monotonic):
        """A controller whose 200s song started at t=1000."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.now_playing = "Test Song"
        pc.now_playing_duration = self.DURATION
        pc.playback_id = PLAYBACK_UID
        pc.is_paused = False
        pc.stream_manager.kill_ffmpeg = MagicMock()
        mock_monotonic.return_value = 1000
        pc.start_song(PLAYBACK_UID)
        return pc

    def test_ends_a_song_once_it_overruns(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        pc = self._playing(test_prefs, mock_monotonic)
        reasons = []
        pc.events.on("song_ended", lambda reason=None, sung=False: reasons.append(reason))

        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S - 1
        pc.end_if_overran()
        assert pc.is_playing is True

        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S + 1
        pc.end_if_overran()
        assert pc.is_playing is False
        assert reasons == ["no end reported"]

    def test_a_pause_holds_the_deadline_back(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        pc = self._playing(test_prefs, mock_monotonic)

        mock_monotonic.return_value = 1100
        pc.pause()
        mock_monotonic.return_value = 1400
        pc.end_if_overran()
        assert pc.is_playing is True, "a paused song is never overdue"
        pc.pause()

        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S + 1
        pc.end_if_overran()
        assert pc.is_playing is True, "the 300s paused are added back"

        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S + 301
        pc.end_if_overran()
        assert pc.is_playing is False

    def test_a_restart_starts_the_deadline_over(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        pc = self._playing(test_prefs, mock_monotonic)

        mock_monotonic.return_value = 1150
        pc.restart()
        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S + 1
        pc.end_if_overran()

        assert pc.is_playing is True

    def test_a_repeated_start_report_does_not_move_the_deadline(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        """HLS players refetch the playlist, and each fetch reports a start."""
        pc = self._playing(test_prefs, mock_monotonic)

        mock_monotonic.return_value = 1150
        pc.start_song(PLAYBACK_UID)
        mock_monotonic.return_value = 1000 + self.DURATION + OVERRUN_MARGIN_S + 1
        pc.end_if_overran()

        assert pc.is_playing is False

    def test_no_deadline_without_a_duration(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID
        mock_monotonic.return_value = 1000
        pc.start_song(PLAYBACK_UID)

        mock_monotonic.return_value = 1_000_000
        pc.end_if_overran()

        assert pc.is_playing is True

    def test_a_song_that_ended_leaves_no_deadline_behind(
        self, mock_monotonic, mock_delete, mock_sleep, test_prefs
    ):
        pc = self._playing(test_prefs, mock_monotonic)
        pc.end_song("complete", PLAYBACK_UID)
        reasons = []
        pc.events.on("song_ended", lambda reason=None, sung=False: reasons.append(reason))

        mock_monotonic.return_value = 1_000_000
        pc.end_if_overran()

        assert reasons == []


class TestPlaybackControllerGetNowPlaying:
    """Tests for PlaybackController.get_now_playing method."""

    def test_get_now_playing_returns_state(self, test_prefs):
        """Test that get_now_playing returns current state."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.now_playing_user = "TestUser"
        pc.now_playing_transpose = 2
        pc.is_paused = False

        state = pc.get_now_playing()

        assert state["now_playing"] == "Test Song"
        assert state["now_playing_user"] == "TestUser"
        assert state["now_playing_transpose"] == 2
        assert state["is_paused"] is False

    def test_reports_a_claimed_song_as_loading(self, test_prefs):
        """A claimed song with no title yet is surfaced as loading."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.claim("/songs/Test Song.mp4", "TestUser")

        state = pc.get_now_playing()

        assert state["now_playing"] is None
        assert state["now_loading"] == "/songs/Test Song.mp4"
        assert state["now_playing_user"] == "TestUser"

    def test_a_playing_song_is_not_also_loading(self, test_prefs):
        """Once the title is set the song is playing, not loading."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.claim("/songs/Test Song.mp4", "TestUser")
        pc.now_playing = "Test Song"

        assert pc.get_now_playing()["now_loading"] is None

    def test_nothing_is_loading_when_idle(self, test_prefs):
        """No claim, no loading song."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)

        assert pc.get_now_playing()["now_loading"] is None


class TestPlaybackControllerResetNowPlaying:
    """Tests for PlaybackController.reset_now_playing method."""

    def test_reset_clears_all_state(self, test_prefs):
        """Test that reset clears all state."""
        events = EventSystem()
        filename_fn = lambda x, remove_youtube_id=True: x

        pc = PlaybackController(test_prefs, events, filename_fn)
        pc.now_playing = "Test Song"
        pc.now_playing_user = "TestUser"
        pc.is_playing = True
        pc.is_paused = False
        pc.start_requested = True

        pc.reset_now_playing()

        assert pc.now_playing is None
        assert pc.now_playing_user is None
        assert pc.is_playing is False
        assert pc.is_paused is True
        # A press during a song must not carry into the next one.
        assert pc.start_requested is False


@patch("pikaraoke.lib.playback_controller.time.sleep")
@patch("pikaraoke.lib.playback_controller.time.monotonic")
class TestPlaybackControllerStartWatchdog:
    """play_file waits for a confirmed start, staying asleep while FFmpeg keeps
    producing segments and giving up only on a stall or the hard cap."""

    def _controller(self, test_prefs, progress=None):
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)
        pc.now_playing = "Test Song"
        pc.playback_id = PLAYBACK_UID
        pc.stream_manager.kill_ffmpeg = MagicMock()
        if progress is not None:
            pc.stream_manager.transcode_progress = MagicMock(side_effect=progress)
        return pc

    @staticmethod
    def _progress(kind):
        if kind == "healthy":
            # A fresh (count, bytes) signature every tick: FFmpeg never stalls.
            return [(i, i * 1000) for i in range(1, 5000)]
        if kind == "stall_after_5":
            values = [(i, i * 1000) for i in range(1, 6)]
            return values + [values[-1]] * 4990
        # "none" -> nothing to watch (no transcode, e.g. progressive passthrough)
        return [None] * 5000

    @staticmethod
    def _clock(mock_monotonic):
        # Advance 1s per read so the wait runs in bounded iterations, not real time.
        values = iter(range(0, 1000))
        mock_monotonic.side_effect = lambda: next(values)

    def test_returns_true_when_the_start_is_already_confirmed(
        self, mock_monotonic, mock_sleep, test_prefs
    ):
        pc = self._controller(test_prefs)
        self._clock(mock_monotonic)
        pc.is_playing = True

        assert pc._wait_for_start() is True
        # It bailed out on the first check and left no watchdog state behind.
        assert pc._start_watchdog_started_at is None
        assert pc._last_progress_sig is None

    def test_keeps_waiting_past_the_stall_window_while_ffmpeg_progresses(
        self, mock_monotonic, mock_sleep, test_prefs
    ):
        """A healthy transcode must not be cut at the stall window; the wait
        only ends at the hard cap, long after the stall window has passed."""
        pc = self._controller(test_prefs, self._progress("healthy"))
        self._clock(mock_monotonic)

        assert pc._wait_for_start() is False
        # It ran to the hard cap, well past the stall window, because progress never stopped.
        assert pc.stream_manager.transcode_progress.call_count >= START_WATCHDOG_HARD_S - 1

    def test_gives_up_when_ffmpeg_stalls_before_the_hard_cap(
        self, mock_monotonic, mock_sleep, test_prefs
    ):
        pc = self._controller(test_prefs, self._progress("stall_after_5"))
        self._clock(mock_monotonic)

        assert pc._wait_for_start() is False
        # It bailed out at the stall window, well before the (much later) hard cap.
        assert START_WATCHDOG_STALL_S < pc.stream_manager.transcode_progress.call_count
        assert pc.stream_manager.transcode_progress.call_count < START_WATCHDOG_HARD_S

    def test_gives_up_when_nothing_is_producing_and_no_start(
        self, mock_monotonic, mock_sleep, test_prefs
    ):
        pc = self._controller(test_prefs, self._progress("none"))
        self._clock(mock_monotonic)

        assert pc._wait_for_start() is False

    def test_a_confirmed_start_arms_the_end_deadline(self, mock_monotonic, mock_sleep, test_prefs):
        """The client confirming a start is what arms the end-of-song deadline."""
        pc = self._controller(test_prefs, self._progress("healthy"))
        pc.now_playing_duration = 120
        mock_monotonic.return_value = 100

        pc.start_song(PLAYBACK_UID)

        assert pc.is_playing is True
        assert pc._deadline == 100 + 120 + OVERRUN_MARGIN_S


class TestPlaybackControllerManualStart:
    """Tests for the manual-start flag used when autoplay is off."""

    def test_request_start_arms_flag(self, test_prefs):
        """request_start sets the flag the run loop consumes."""
        pc = PlaybackController(test_prefs, EventSystem(), lambda x, remove_youtube_id=True: x)

        assert pc.start_requested is False
        pc.request_start()
        assert pc.start_requested is True
