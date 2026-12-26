"""Unit tests for Karaoke utility methods."""


class TestConvertPreferenceValue:
    """Tests for the _convert_value method (now in PreferenceManager)."""

    def test_convert_true_values(self):
        """Test conversion of truthy string values."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value("true") is True
        assert prefs._convert_value("True") is True
        assert prefs._convert_value("TRUE") is True
        assert prefs._convert_value("yes") is True
        assert prefs._convert_value("on") is True

    def test_convert_false_values(self):
        """Test conversion of falsy string values."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value("false") is False
        assert prefs._convert_value("False") is False
        assert prefs._convert_value("FALSE") is False
        assert prefs._convert_value("no") is False
        assert prefs._convert_value("off") is False

    def test_convert_integer_values(self):
        """Test conversion of integer string values."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value("42") == 42
        assert prefs._convert_value("0") == 0
        assert prefs._convert_value("-5") == -5

    def test_convert_float_values(self):
        """Test conversion of float string values."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value("3.14") == 3.14
        assert prefs._convert_value("0.5") == 0.5
        assert prefs._convert_value("-2.5") == -2.5

    def test_convert_string_passthrough(self):
        """Test that non-special strings pass through unchanged."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value("hello") == "hello"
        assert prefs._convert_value("some text") == "some text"
        assert prefs._convert_value("/path/to/file") == "/path/to/file"

    def test_convert_non_string_passthrough(self):
        """Test that non-string values pass through unchanged."""
        from pikaraoke.lib.preference_manager import PreferenceManager

        prefs = PreferenceManager()
        assert prefs._convert_value(42) == 42
        assert prefs._convert_value(3.14) == 3.14
        assert prefs._convert_value(True) is True
        assert prefs._convert_value(None) is None


class TestGetNowPlaying:
    """Tests for the get_now_playing method."""

    def test_get_now_playing_empty(self, mock_karaoke):
        """Test now playing state when nothing is playing."""
        result = mock_karaoke.get_now_playing()

        assert result["now_playing"] is None
        assert result["now_playing_user"] is None
        assert result["now_playing_position"] is None
        assert result["up_next"] is None
        assert result["is_paused"] is True
        assert result["volume"] == 0.85

    def test_get_now_playing_with_song(self, mock_karaoke):
        """Test now playing state with active song."""
        pc = mock_karaoke.playback_controller
        pc.now_playing = "Test Song"
        pc.now_playing_user = "TestUser"
        pc.now_playing_duration = 180
        pc.now_playing_transpose = 2
        pc.is_paused = False
        mock_karaoke.volume = 0.7

        result = mock_karaoke.get_now_playing()

        assert result["now_playing"] == "Test Song"
        assert result["now_playing_user"] == "TestUser"
        assert result["now_playing_duration"] == 180
        assert result["now_playing_position"] is None
        assert result["now_playing_transpose"] == 2
        assert result["is_paused"] is False
        assert result["volume"] == 0.7

    def test_get_now_playing_carries_session_name(self, mock_karaoke):
        """The splash screen never reloads, so it reads the session name from here."""
        mock_karaoke.play_history.session = {"name": "Saturday Night"}

        assert mock_karaoke.get_now_playing()["session_name"] == "Saturday Night"

    def test_get_now_playing_session_name_is_none_without_a_session(self, mock_karaoke):
        """An unnamed or absent session must not surface a name on the splash."""
        assert mock_karaoke.get_now_playing()["session_name"] is None

    def test_get_now_playing_reports_an_unnamed_session_as_active(self, mock_karaoke):
        """The KJ singer field gates on has_session, so it cannot follow the name.

        An unnamed session is still a session; conflating the two would lock a
        host out of KJ mode until they got around to naming the night.
        """
        mock_karaoke.play_history.session = {"name": None}

        result = mock_karaoke.get_now_playing()

        assert result["has_session"] is True
        assert result["session_name"] is None

    def test_get_now_playing_reports_no_session(self, mock_karaoke):
        assert mock_karaoke.get_now_playing()["has_session"] is False

    def test_get_now_playing_with_queue(self, mock_karaoke):
        """Test now playing shows up_next from queue."""
        mock_karaoke.queue_manager.enqueue("/songs/Next Song---dQw4w9WgXcQ.mp4", "NextUser")

        result = mock_karaoke.get_now_playing()

        assert result["up_next"] == "Next Song"
        assert result["next_user"] == "NextUser"

    def test_get_now_playing_carries_cued_song_duration(self, mock_karaoke):
        """The focus bar needs the waiting song's stored length before it starts."""
        from pikaraoke.lib.library_scanner import build_song_record

        path = "/songs/Next Song---dQw4w9WgXcQ.mp4"
        mock_karaoke.db.insert_songs([build_song_record(path)])
        mock_karaoke.db.set_duration(path, 183)
        mock_karaoke.queue_manager.enqueue(path, "NextUser")

        assert mock_karaoke.get_now_playing()["up_next_duration"] == 183

    def test_get_now_playing_cued_duration_is_none_when_unfilled(self, mock_karaoke):
        """A never-probed song leaves the bar an empty track, not an error."""
        mock_karaoke.queue_manager.enqueue("/songs/Next Song---dQw4w9WgXcQ.mp4", "NextUser")

        assert mock_karaoke.get_now_playing()["up_next_duration"] is None


class TestResetNowPlaying:
    """Tests for the reset_now_playing method."""

    def test_reset_now_playing(self, mock_karaoke):
        """Test that reset clears all now playing state."""
        pc = mock_karaoke.playback_controller
        pc.now_playing = "Test Song"
        pc.now_playing_filename = "/songs/test.mp4"
        pc.now_playing_user = "TestUser"
        pc.now_playing_url = "http://localhost/stream"
        pc.now_playing_transpose = 3
        pc.now_playing_duration = 200
        pc.is_paused = False
        pc.is_playing = True

        mock_karaoke.reset_now_playing()

        assert pc.now_playing is None
        assert pc.now_playing_filename is None
        assert pc.now_playing_user is None
        assert pc.now_playing_url is None
        assert pc.now_playing_transpose == 0
        assert pc.now_playing_duration is None
        assert pc.now_playing_position is None
        assert pc.is_paused is True
        assert pc.is_playing is False

    def test_reset_now_playing_resets_volume_to_preference(self, mock_karaoke):
        """Test that reset restores volume to user's saved preference."""
        # Set a custom volume preference
        mock_karaoke.preferences.set("volume", "0.7")

        # Change volume during playback
        mock_karaoke.volume = 0.3

        # Reset should restore volume to preference value
        mock_karaoke.reset_now_playing()

        assert mock_karaoke.volume == 0.7

    def test_reset_now_playing_resets_volume_to_default_when_no_preference(self, mock_karaoke):
        """Test that reset uses default volume when no preference is set."""
        # Ensure no volume preference is set (using defaults)
        # Clear any existing preference that might have been set
        current_volume_pref = mock_karaoke.preferences.get("volume")
        if current_volume_pref is not None:
            # Remove the preference by clearing and reloading defaults
            mock_karaoke.preferences.clear()

        # Change volume during playback
        mock_karaoke.volume = 0.3

        # Reset should restore volume to default (0.85)
        mock_karaoke.reset_now_playing()

        assert mock_karaoke.volume == 0.85


class TestPause:
    """Tests for the pause method."""

    def test_pause_when_playing(self, mock_karaoke):
        """Test pausing when a song is playing."""
        pc = mock_karaoke.playback_controller
        pc.is_playing = True
        pc.is_paused = False
        pc.now_playing = "Test Song"

        result = pc.pause()

        assert result is True
        assert pc.is_paused is True

    def test_resume_when_paused(self, mock_karaoke):
        """Test resuming when a song is paused."""
        pc = mock_karaoke.playback_controller
        pc.is_playing = True
        pc.is_paused = True
        pc.now_playing = "Test Song"

        result = pc.pause()

        assert result is True
        assert pc.is_paused is False

    def test_pause_when_nothing_playing(self, mock_karaoke):
        """Test pause returns False when nothing is playing."""
        mock_karaoke.playback_controller.is_playing = False

        result = mock_karaoke.playback_controller.pause()

        assert result is False


class TestVolumeChange:
    """Tests for the volume_change method."""

    def test_set_volume(self, mock_karaoke):
        """Test setting volume to a specific level."""
        result = mock_karaoke.volume_change(0.5)

        assert result is True
        assert mock_karaoke.volume == 0.5

    def test_set_volume_max(self, mock_karaoke):
        """Test setting volume to maximum."""
        result = mock_karaoke.volume_change(1.0)

        assert result is True
        assert mock_karaoke.volume == 1.0

    def test_set_volume_min(self, mock_karaoke):
        """Test setting volume to minimum."""
        result = mock_karaoke.volume_change(0.0)

        assert result is True
        assert mock_karaoke.volume == 0.0


class TestVolUp:
    """Tests for the vol_up method."""

    def test_increase_volume(self, mock_karaoke):
        """Test increasing volume by 10%."""
        mock_karaoke.volume = 0.5

        mock_karaoke.vol_up()

        assert mock_karaoke.volume == 0.6

    def test_increase_near_max(self, mock_karaoke):
        """Test increasing volume is clamped to 1.0."""
        mock_karaoke.volume = 0.95

        mock_karaoke.vol_up()

        assert mock_karaoke.volume == 1.0


class TestVolDown:
    """Tests for the vol_down method."""

    def test_decrease_volume(self, mock_karaoke):
        """Test decreasing volume by 10%."""
        mock_karaoke.volume = 0.5

        mock_karaoke.vol_down()

        assert mock_karaoke.volume == 0.4

    def test_decrease_near_min(self, mock_karaoke):
        """Test decreasing volume is clamped to 0.0."""
        mock_karaoke.volume = 0.05

        mock_karaoke.vol_down()

        assert mock_karaoke.volume == 0.0


class TestRestart:
    """Tests for the restart method."""

    def test_restart_when_playing(self, mock_karaoke):
        """Test restarting when a song is playing."""
        pc = mock_karaoke.playback_controller
        pc.is_playing = True
        pc.is_paused = True
        pc.now_playing = "Test Song"

        result = mock_karaoke.restart()

        assert result is True
        assert pc.is_paused is False

    def test_restart_when_nothing_playing(self, mock_karaoke):
        """Test restart returns False when nothing is playing."""
        mock_karaoke.playback_controller.is_playing = False

        result = mock_karaoke.restart()

        assert result is False

    def test_restart_recues_to_wait_when_autoplay_off(self, mock_karaoke_with_songs):
        """Autoplay off: restart returns the song to the head, keeping its key."""
        k = mock_karaoke_with_songs
        k.preferences.set("autoplay", "False")
        path = "/songs/Artist - Song One---abc123.mp4"
        pc = k.playback_controller
        pc.now_playing = "Artist - Song One"
        pc.now_playing_filename = path
        pc.now_playing_user = "Alice"
        pc.now_playing_transpose = 3
        pc.is_playing = True

        result = k.restart()

        assert result is True
        assert k.queue_manager.queue[0]["file"] == path
        assert k.queue_manager.queue[0]["semitones"] == 3
        assert pc.skipped_reasons == ["restart"]

    def test_restart_replays_in_place_when_autoplay_on(self, mock_karaoke_with_songs):
        """Autoplay on: restart replays from the top without re-queuing."""
        k = mock_karaoke_with_songs
        k.preferences.set("autoplay", "True")
        pc = k.playback_controller
        pc.now_playing = "Artist - Song One"
        pc.now_playing_filename = "/songs/Artist - Song One---abc123.mp4"
        pc.now_playing_user = "Alice"
        pc.is_playing = True

        result = k.restart()

        assert result is True
        assert pc.is_paused is False
        assert pc.skipped_reasons == []
        assert k.queue_manager.queue == []


class TestSkip:
    """Tests for the skip method."""

    def test_skip_delegates_to_player_when_playing(self, mock_karaoke):
        """A playing song is skipped by the player, as before."""
        pc = mock_karaoke.playback_controller
        pc.is_playing = True

        result = mock_karaoke.skip()

        assert result is True
        assert pc.skipped_reasons == ["skip"]

    def test_skip_drops_the_cued_song_when_nothing_playing(self, mock_karaoke):
        """Autoplay off: skipping the waiting song removes it from the queue head."""
        k = mock_karaoke
        k.queue_manager.enqueue("/songs/Waiting Song---abc123.mp4", "Alice")
        k.queue_manager.enqueue("/songs/Next Song---def456.mp4", "Bob")
        k.playback_controller.is_playing = False
        notes: list[str] = []
        k.events.on("notification", lambda message, category=None: notes.append(message))

        result = k.skip()

        assert result is True
        assert [item["file"] for item in k.queue_manager.queue] == ["/songs/Next Song---def456.mp4"]
        assert any("Waiting Song" in note for note in notes)

    def test_skip_returns_false_when_nothing_playing_or_queued(self, mock_karaoke):
        """Nothing to skip and nothing cued: a no-op that reports it did nothing."""
        mock_karaoke.playback_controller.is_playing = False

        assert mock_karaoke.skip() is False


class TestStop:
    """Tests for the stop method."""

    def test_stop_sets_running_false(self, mock_karaoke):
        """Test that stop sets running to False."""
        mock_karaoke.running = True

        mock_karaoke.stop()

        assert mock_karaoke.running is False

    def test_stop_releases_the_wake_lock(self, mock_karaoke):
        """Test that stop releases the keep-awake lock."""
        mock_karaoke.preferences.set("keep_awake", "True")

        mock_karaoke.stop()

        assert mock_karaoke.keep_awake is False


class TestKeepAwake:
    """Tests for the keep_awake preference driving the wake lock."""

    def test_enabling_preference_acquires_lock(self, mock_karaoke):
        """Test that setting the preference starts the wake lock."""
        mock_karaoke.preferences.set("keep_awake", "True")

        assert mock_karaoke.keep_awake is True

    def test_disabling_preference_releases_lock(self, mock_karaoke):
        """Test that unsetting the preference stops the wake lock."""
        mock_karaoke.preferences.set("keep_awake", "True")

        mock_karaoke.preferences.set("keep_awake", "False")

        assert mock_karaoke.keep_awake is False

    def test_resetting_preferences_releases_lock(self, mock_karaoke):
        """Test that clearing preferences returns the lock to its default off state."""
        mock_karaoke.preferences.set("keep_awake", "True")

        mock_karaoke.preferences.reset_all()

        assert mock_karaoke.keep_awake is False


class TestTransposeCurrent:
    """Tests for transpose_current, which restarts a song in a new key."""

    def _start_playing(self, k, path="/songs/Artist - Song One---abc123.mp4"):
        k.playback_controller.now_playing = "Artist - Song One"
        k.playback_controller.now_playing_filename = path
        k.playback_controller.now_playing_user = "Alice"
        k.playback_controller.is_playing = True
        return path

    def test_transpose_requeues_and_skips_with_its_own_reason(self, mock_karaoke_with_songs):
        """Play history tells a restart from a skip by the reason alone."""
        k = mock_karaoke_with_songs
        path = self._start_playing(k)

        k.transpose_current(2)

        assert k.queue_manager.queue[0]["file"] == path
        assert k.queue_manager.queue[0]["semitones"] == 2
        assert k.playback_controller.skipped_reasons == ["transpose"]

    def test_transpose_saves_the_key_against_the_singer(self, mock_karaoke_with_songs):
        """A key set after the song starts is remembered, like the pending slider's."""
        k = mock_karaoke_with_songs
        path = self._start_playing(k)

        k.transpose_current(2)

        k.singer_manager.save_key.assert_called_once_with("Alice", path, 2)

    def test_transpose_does_not_save_when_the_requeue_is_refused(self, mock_karaoke_with_songs):
        """A key the singer never got to sing in is not worth remembering."""
        k = mock_karaoke_with_songs
        path = self._start_playing(k)
        k.queue_manager.enqueue(path, "Bob")

        k.transpose_current(2)

        k.singer_manager.save_key.assert_not_called()

    def test_transpose_keeps_playing_when_the_requeue_is_refused(self, mock_karaoke_with_songs):
        """A refused requeue must not skip: the singer would lose their turn.

        The song is already queued again further down, so enqueue() declines it.
        Skipping anyway would end the song with nothing to restart it, and leave
        play history holding the play open for a restart that never comes.
        """
        k = mock_karaoke_with_songs
        path = self._start_playing(k)
        k.queue_manager.enqueue(path, "Bob")

        k.transpose_current(2)

        assert k.playback_controller.skipped_reasons == []
        assert k.playback_controller.now_playing == "Artist - Song One"

    def test_transpose_with_nothing_playing_does_nothing(self, mock_karaoke_with_songs):
        mock_karaoke_with_songs.transpose_current(2)

        assert mock_karaoke_with_songs.playback_controller.skipped_reasons == []


class TestRegisterDownloadedSong:
    """Tests for the register_downloaded_song method."""

    def _call(self, k):
        from pikaraoke.karaoke import Karaoke

        Karaoke.register_downloaded_song(k, "/songs/Song---abc12345678.mp4", "abc12345678")

    def test_song_is_registered_before_browsers_are_told(self):
        """The search page queues off this event, so the library must know the song first."""
        from unittest.mock import MagicMock

        k = MagicMock()
        order = MagicMock()
        k.song_manager.register_song = order.register
        k.socketio.emit = order.emit

        self._call(k)

        assert [name for name, _, _ in order.mock_calls] == ["register", "emit"]

    def test_broadcast_carries_the_id_and_path_the_row_rewrite_needs(self):
        """The page matches rows by YouTube ID and builds the queue link from the path."""
        from unittest.mock import MagicMock

        k = MagicMock()
        # Auto-rename off (or no confident match): the announced path is the one
        # that was downloaded. The renamed-path case is covered in
        # test_autorename_downloads.py.
        k._autorename_download.side_effect = lambda path: path

        self._call(k)

        k.socketio.emit.assert_called_once_with(
            "song_downloaded",
            {"youtube_id": "abc12345678", "path": "/songs/Song---abc12345678.mp4"},
            namespace="/",
        )
