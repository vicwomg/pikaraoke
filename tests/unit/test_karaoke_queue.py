"""Unit tests for Karaoke queue operations."""

import pytest

from pikaraoke.karaoke import SongInUseError


class TestEnqueue:
    """Tests for the enqueue method."""

    def test_enqueue_adds_song_to_queue(self, mock_karaoke):
        """Test that enqueue adds a song to the queue."""
        result = mock_karaoke.queue_manager.enqueue("/songs/test---dQw4w9WgXcQ.mp4", "TestUser")

        assert len(mock_karaoke.queue_manager.queue) == 1
        assert mock_karaoke.queue_manager.queue[0]["file"] == "/songs/test---dQw4w9WgXcQ.mp4"
        assert mock_karaoke.queue_manager.queue[0]["user"] == "TestUser"
        assert mock_karaoke.queue_manager.queue[0]["title"] == "test"
        assert mock_karaoke.queue_manager.queue[0]["semitones"] == 0
        assert result[0] is True

    def test_enqueue_with_semitones(self, mock_karaoke):
        """Test that enqueue respects semitones parameter."""
        mock_karaoke.queue_manager.enqueue("/songs/test---abc123.mp4", "TestUser", semitones=3)

        assert mock_karaoke.queue_manager.queue[0]["semitones"] == 3

    def test_enqueue_duplicate_song_rejected(self, mock_karaoke):
        """Test that the same song cannot be added twice."""
        mock_karaoke.queue_manager.enqueue("/songs/test---abc123.mp4", "User1")
        result = mock_karaoke.queue_manager.enqueue("/songs/test---abc123.mp4", "User2")

        assert isinstance(result, list)
        assert result[0] is False
        assert isinstance(result[1], str)
        assert len(mock_karaoke.queue_manager.queue) == 1

    def test_enqueue_add_to_front(self, mock_karaoke):
        """Test that add_to_front puts song at position 0."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")
        mock_karaoke.queue_manager.enqueue("/songs/song3---ghi.mp4", "User3", add_to_front=True)

        assert mock_karaoke.queue_manager.queue[0]["file"] == "/songs/song3---ghi.mp4"
        assert len(mock_karaoke.queue_manager.queue) == 3

    def test_enqueue_user_limit_enforced(self, mock_karaoke):
        """Test that user song limit is enforced."""
        mock_karaoke.preferences.set("limit_user_songs_by", 2)

        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "LimitedUser")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "LimitedUser")
        result = mock_karaoke.queue_manager.enqueue("/songs/song3---ghi.mp4", "LimitedUser")

        assert result[0] is False
        assert len(mock_karaoke.queue_manager.queue) == 2

    def test_enqueue_user_limit_not_applied_to_pikaraoke(self, mock_karaoke):
        """Test that Pikaraoke user bypasses song limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 1)

        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "Pikaraoke")
        result = mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "Pikaraoke")

        assert result[0] is True
        assert len(mock_karaoke.queue_manager.queue) == 2

    def test_enqueue_user_limit_not_applied_to_randomizer(self, mock_karaoke):
        """Test that Randomizer user bypasses song limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 1)

        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "Randomizer")
        result = mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "Randomizer")

        assert result[0] is True
        assert len(mock_karaoke.queue_manager.queue) == 2


class TestQueueEdit:
    """Tests for the queue_edit method."""

    def test_queue_edit_move_up(self, mock_karaoke):
        """Test moving a song up in the queue."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")
        mock_karaoke.queue_manager.enqueue("/songs/song3---ghi.mp4", "User3")

        result = mock_karaoke.queue_manager.queue_edit("/songs/song3---ghi.mp4", "up")

        assert result is True
        assert mock_karaoke.queue_manager.queue[1]["file"] == "/songs/song3---ghi.mp4"

    def test_queue_edit_move_down(self, mock_karaoke):
        """Test moving a song down in the queue."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")
        mock_karaoke.queue_manager.enqueue("/songs/song3---ghi.mp4", "User3")

        result = mock_karaoke.queue_manager.queue_edit("/songs/song1---abc.mp4", "down")

        assert result is True
        assert mock_karaoke.queue_manager.queue[1]["file"] == "/songs/song1---abc.mp4"

    def test_queue_edit_delete(self, mock_karaoke):
        """Test deleting a song from the queue."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")

        result = mock_karaoke.queue_manager.queue_edit("/songs/song1---abc.mp4", "delete")

        assert result is True
        assert len(mock_karaoke.queue_manager.queue) == 1
        assert mock_karaoke.queue_manager.queue[0]["file"] == "/songs/song2---def.mp4"

    def test_queue_edit_move_up_first_song_fails(self, mock_karaoke):
        """Test that moving the first song up fails gracefully."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")

        result = mock_karaoke.queue_manager.queue_edit("/songs/song1---abc.mp4", "up")

        assert result is False
        assert mock_karaoke.queue_manager.queue[0]["file"] == "/songs/song1---abc.mp4"

    def test_queue_edit_move_down_last_song_fails(self, mock_karaoke):
        """Test that moving the last song down fails gracefully."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")

        result = mock_karaoke.queue_manager.queue_edit("/songs/song2---def.mp4", "down")

        assert result is False
        assert mock_karaoke.queue_manager.queue[1]["file"] == "/songs/song2---def.mp4"

    def test_queue_edit_nonexistent_song_fails(self, mock_karaoke):
        """Test that editing a non-existent song fails."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        result = mock_karaoke.queue_manager.queue_edit("nonexistent.mp4", "delete")

        assert result is False
        assert len(mock_karaoke.queue_manager.queue) == 1

    def test_queue_edit_invalid_action_fails(self, mock_karaoke):
        """Test that an invalid action fails."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        result = mock_karaoke.queue_manager.queue_edit("song1---abc.mp4", "invalid")

        assert result is False


class TestQueueAddRandom:
    """Tests for the queue_add_random method."""

    def test_queue_add_random_adds_songs(self, mock_karaoke_with_songs):
        """Test that random songs are added to the queue."""
        result = mock_karaoke_with_songs.queue_manager.queue_add_random(3)

        assert result is True
        assert len(mock_karaoke_with_songs.queue_manager.queue) == 3

    def test_queue_add_random_no_duplicates(self, mock_karaoke_with_songs):
        """Test that random doesn't add songs already in queue."""
        mock_karaoke_with_songs.queue_manager.enqueue(
            "/songs/Artist - Song One---abc123.mp4", "User1"
        )

        mock_karaoke_with_songs.queue_manager.queue_add_random(4)

        files = [item["file"] for item in mock_karaoke_with_songs.queue_manager.queue]
        assert len(files) == len(set(files))  # No duplicates

    def test_queue_add_random_empty_library_fails(self, mock_karaoke):
        """Test that adding random from empty library fails."""
        result = mock_karaoke.queue_manager.queue_add_random(3)

        assert result is False
        assert len(mock_karaoke.queue_manager.queue) == 0

    def test_queue_add_random_partial_when_not_enough_songs(self, mock_karaoke_with_songs):
        """Test that it adds what it can when requesting more than available."""
        result = mock_karaoke_with_songs.queue_manager.queue_add_random(10)

        assert result is False  # Returns False when ran out
        assert len(mock_karaoke_with_songs.queue_manager.queue) == 5  # Added all available


class TestQueueClear:
    """Tests for the queue_clear method."""

    def test_queue_clear_empties_queue(self, mock_karaoke):
        """Test that queue_clear removes all songs."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User2")

        mock_karaoke.queue_manager.queue_clear()

        assert len(mock_karaoke.queue_manager.queue) == 0


class TestRenameSong:
    """A queued song can be renamed and still plays when its turn arrives."""

    SONG = "/songs/Old Name---dQw4w9WgXcQ.mp4"
    NEW_STEM = "New Name---dQw4w9WgXcQ"

    def test_the_queue_entry_follows_the_file(self, mock_karaoke):
        mock_karaoke.queue_manager.enqueue(self.SONG, "Singer", semitones=3)

        new_path = mock_karaoke.rename_song(self.SONG, self.NEW_STEM)

        entry = mock_karaoke.queue_manager.queue[0]
        assert entry["file"] == new_path
        assert entry["title"] == "New Name"
        assert entry["user"] == "Singer"
        assert entry["semitones"] == 3

    def test_the_position_is_kept(self, mock_karaoke):
        mock_karaoke.queue_manager.enqueue("/songs/First---aaaaaaaaaaa.mp4", "A")
        mock_karaoke.queue_manager.enqueue(self.SONG, "B")
        mock_karaoke.queue_manager.enqueue("/songs/Third---ccccccccccc.mp4", "C")

        mock_karaoke.rename_song(self.SONG, self.NEW_STEM)

        assert [item["title"] for item in mock_karaoke.queue_manager.queue] == [
            "First",
            "New Name",
            "Third",
        ]

    def test_renaming_a_queued_song_announces_the_new_title(self, mock_karaoke):
        mock_karaoke.queue_manager.enqueue(self.SONG, "Singer")
        emitted = []
        mock_karaoke.events.on("queue_update", lambda: emitted.append(True))

        mock_karaoke.rename_song(self.SONG, self.NEW_STEM)

        assert emitted

    def test_a_song_that_is_not_queued_renames_anyway(self, mock_karaoke):
        new_path = mock_karaoke.rename_song(self.SONG, self.NEW_STEM)

        assert new_path == "/songs/New Name---dQw4w9WgXcQ.mp4"
        assert mock_karaoke.queue_manager.queue == []

    def test_the_claimed_song_is_refused(self, mock_karaoke):
        mock_karaoke.song_manager.songs.add(self.SONG)
        mock_karaoke.queue_manager.enqueue(self.SONG, "Singer")
        mock_karaoke.playback_controller.now_playing_filename = self.SONG

        with pytest.raises(SongInUseError):
            mock_karaoke.rename_song(self.SONG, self.NEW_STEM)

        assert mock_karaoke.queue_manager.queue[0]["file"] == self.SONG
        assert self.SONG in mock_karaoke.song_manager.songs


class TestIsSongInQueue:
    """Tests for the is_song_in_queue method."""

    def test_is_song_in_queue_true(self, mock_karaoke):
        """Test detection of song in queue."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        assert mock_karaoke.queue_manager.is_song_in_queue("/songs/song1---abc.mp4") is True

    def test_is_song_in_queue_false(self, mock_karaoke):
        """Test detection of song not in queue."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        assert mock_karaoke.queue_manager.is_song_in_queue("/songs/other---xyz.mp4") is False

    def test_is_song_in_queue_empty(self, mock_karaoke):
        """Test with empty queue."""
        assert mock_karaoke.queue_manager.is_song_in_queue("/songs/song1---abc.mp4") is False


class TestIsUserLimited:
    """Tests for the is_user_limited method."""

    def test_is_user_limited_disabled(self, mock_karaoke):
        """Test that limit of 0 means no limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 0)
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User1")

        assert mock_karaoke.queue_manager.is_user_limited("User1") is False

    def test_is_user_limited_under_limit(self, mock_karaoke):
        """Test user under the limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 3)
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        assert mock_karaoke.queue_manager.is_user_limited("User1") is False

    def test_is_user_limited_at_limit(self, mock_karaoke):
        """Test user at the limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 2)
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")
        mock_karaoke.queue_manager.enqueue("/songs/song2---def.mp4", "User1")

        assert mock_karaoke.queue_manager.is_user_limited("User1") is True

    def test_is_user_limited_counts_now_playing(self, mock_karaoke):
        """Test that currently playing song counts toward limit."""
        mock_karaoke.preferences.set("limit_user_songs_by", 2)
        mock_karaoke.playback_controller.now_playing_user = "User1"
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "User1")

        assert mock_karaoke.queue_manager.is_user_limited("User1") is True

    def test_is_user_limited_matches_names_case_insensitively(self, mock_karaoke):
        """One singer typing a different capitalisation is still the same singer."""
        mock_karaoke.preferences.set("limit_user_songs_by", 2)
        mock_karaoke.playback_controller.now_playing_user = "USER1"
        mock_karaoke.queue_manager.enqueue("/songs/song1---abc.mp4", "user1")

        assert mock_karaoke.queue_manager.is_user_limited("User1") is True


class TestFairQueuePosition:
    """Tests for round-robin fair queue insertion."""

    def test_fair_queue_empty_queue(self, mock_karaoke):
        """Test insertion into empty queue goes to position 0."""
        pos = mock_karaoke.queue_manager._calculate_fair_queue_position("UserA")
        assert pos == 0

    def test_fair_queue_first_song_each_user(self, mock_karaoke):
        """Test that first songs from different users append in order."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---aaa.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/song2---bbb.mp4", "UserB")
        mock_karaoke.queue_manager.enqueue("/songs/song3---ccc.mp4", "UserC")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        assert users == ["UserA", "UserB", "UserC"]

    def test_fair_queue_second_song_goes_after_first_round(self, mock_karaoke):
        """Test that user's second song goes after all first-round songs."""
        mock_karaoke.queue_manager.enqueue("/songs/song1---aaa.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/song2---bbb.mp4", "UserB")
        mock_karaoke.queue_manager.enqueue("/songs/song3---ccc.mp4", "UserA")  # UserA's second

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        assert users == ["UserA", "UserB", "UserA"]

    def test_fair_queue_interleaves_users(self, mock_karaoke):
        """Test round-robin interleaving: A1, B1, A2, B2 not A1, A2, B1, B2."""
        mock_karaoke.queue_manager.enqueue("/songs/a1---aaa.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/a2---bbb.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/b1---ccc.mp4", "UserB")
        mock_karaoke.queue_manager.enqueue("/songs/b2---ddd.mp4", "UserB")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        # B's first song should slot in after A's first, before A's second
        assert users == ["UserA", "UserB", "UserA", "UserB"]

    def test_fair_queue_three_users_complex(self, mock_karaoke):
        """Test fair queuing with three users adding multiple songs."""
        # UserA adds 3 songs in a row
        mock_karaoke.queue_manager.enqueue("/songs/a1---a01.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/a2---a02.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/a3---a03.mp4", "UserA")
        # UserB adds 1 song
        mock_karaoke.queue_manager.enqueue("/songs/b1---b01.mp4", "UserB")
        # UserC adds 1 song
        mock_karaoke.queue_manager.enqueue("/songs/c1---c01.mp4", "UserC")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        # Expected: A1, B1, C1, A2, A3 (B and C slot into round 0)
        assert users == ["UserA", "UserB", "UserC", "UserA", "UserA"]

    def test_fair_queue_late_joiner_gets_fair_position(self, mock_karaoke):
        """Test that a new user joining late gets fair position."""
        # UserA adds 2 songs
        mock_karaoke.queue_manager.enqueue("/songs/a1---a01.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/a2---a02.mp4", "UserA")
        # UserB joins and adds their first song
        mock_karaoke.queue_manager.enqueue("/songs/b1---b01.mp4", "UserB")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        # B's first song goes after A's first (round 0), before A's second
        assert users == ["UserA", "UserB", "UserA"]

    def test_fair_queue_preserves_add_to_front(self, mock_karaoke):
        """Test that add_to_front bypasses fair queue logic."""
        mock_karaoke.queue_manager.enqueue("/songs/a1---a01.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/b1---b01.mp4", "UserB")
        mock_karaoke.queue_manager.enqueue("/songs/a2---a02.mp4", "UserA", add_to_front=True)

        # add_to_front should still put song at position 0
        assert mock_karaoke.queue_manager.queue[0]["file"] == "/songs/a2---a02.mp4"

    def test_fair_queue_counts_the_song_on_screen(self, mock_karaoke):
        """The singer at the microphone has had their turn for this round."""
        qm = mock_karaoke.queue_manager
        for index in range(1, 6):
            qm.enqueue(f"/songs/a{index}---a0{index}.mp4", "UserA")
        # UserA's first song leaves the queue for the screen.
        qm.pop_next()
        mock_karaoke.playback_controller.now_playing_user = "UserA"

        qm.enqueue("/songs/b1---b01.mp4", "UserB")
        qm.enqueue("/songs/c1---c01.mp4", "UserC")

        users = [item["user"] for item in qm.queue]
        # Both newcomers sing before UserA's second, not after it.
        assert users == ["UserB", "UserC", "UserA", "UserA", "UserA", "UserA"]

    def test_fair_queue_counts_songs_already_sung(self, mock_karaoke):
        """Turns carry across an empty queue, where position alone forgets them."""
        mock_karaoke.play_history.turns_taken = {"usera": 2}

        mock_karaoke.queue_manager.enqueue("/songs/a3---a03.mp4", "UserA")
        mock_karaoke.queue_manager.enqueue("/songs/b1---b01.mp4", "UserB")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        assert users == ["UserB", "UserA"]

    def test_fair_queue_matches_singers_case_insensitively(self, mock_karaoke):
        """History keys on a folded name, so the queue has to look one up the same way."""
        mock_karaoke.play_history.turns_taken = {"usera": 2}

        mock_karaoke.queue_manager.enqueue("/songs/a3---a03.mp4", "usera")
        mock_karaoke.queue_manager.enqueue("/songs/b1---b01.mp4", "UserB")

        users = [item["user"] for item in mock_karaoke.queue_manager.queue]
        assert users == ["UserB", "usera"]

    def test_fair_queue_latecomer_cannot_claim_missed_rounds(self, mock_karaoke):
        """Somebody walking in at midnight joins the round in progress."""
        qm = mock_karaoke.queue_manager
        mock_karaoke.play_history.turns_taken = {"usera": 3, "userb": 3}
        mock_karaoke.playback_controller.now_playing_user = "UserA"
        qm.enqueue("/songs/b4---b04.mp4", "UserB")

        qm.enqueue("/songs/c1---c01.mp4", "UserC")
        qm.enqueue("/songs/c2---c02.mp4", "UserC")

        users = [item["user"] for item in qm.queue]
        # UserC has sung nothing, so they lead the round, but the three rounds
        # they missed are gone: the second song waits its turn behind UserB.
        assert users == ["UserC", "UserB", "UserC"]

    def test_fair_queue_ranks_the_under_served_first(self, mock_karaoke):
        """Within the round in progress, fewest turns sung goes first."""
        qm = mock_karaoke.queue_manager
        mock_karaoke.play_history.turns_taken = {"usera": 5, "userb": 3, "userc": 1}

        qm.enqueue("/songs/a6---a06.mp4", "UserA")
        qm.enqueue("/songs/b4---b04.mp4", "UserB")
        qm.enqueue("/songs/c2---c02.mp4", "UserC")

        users = [item["user"] for item in qm.queue]
        # The cap holds them all to one round; it no longer levels them inside it.
        assert users == ["UserC", "UserB", "UserA"]

    def test_fair_queue_ignores_songs_the_system_queued(self, mock_karaoke):
        """Filler nobody asked for holds no turn, so it cannot flatten the rounds."""
        qm = mock_karaoke.queue_manager
        mock_karaoke.play_history.turns_taken = {"randomizer": 6, "usera": 2}

        qm.enqueue("/songs/a3---a03.mp4", "UserA")
        qm.enqueue("/songs/b1---b01.mp4", "UserB")

        users = [item["user"] for item in qm.queue]
        # UserB has sung nothing tonight, so six rounds of filler cannot demote them.
        assert users == ["UserB", "UserA"]

    def test_fair_queue_ignores_filler_on_screen(self, mock_karaoke):
        """A random song at the microphone is nobody's turn either."""
        qm = mock_karaoke.queue_manager
        mock_karaoke.play_history.turns_taken = {"randomizer": 1, "usera": 1}
        mock_karaoke.playback_controller.now_playing_user = "Randomizer"

        qm.enqueue("/songs/a2---a02.mp4", "UserA")
        qm.enqueue("/songs/b1---b01.mp4", "UserB")

        users = [item["user"] for item in qm.queue]
        assert users == ["UserB", "UserA"]


class TestRenameSinger:
    """The orchestrator moving a singer across the queue, screen, history and row."""

    def _row(self, singer_id, name):
        return {"id": singer_id, "name": name, "created_at": "now"}

    def test_a_free_name_moves_everything(self, mock_karaoke):
        mock_karaoke.singer_manager.find.side_effect = lambda n: (
            self._row(1, "Dvae") if n.lower() == "dvae" else None
        )
        mock_karaoke.queue_manager.enqueue("/songs/s1---abc.mp4", "Dvae")
        mock_karaoke.playback_controller.now_playing_user = "Dvae"
        mock_karaoke.play_history._current_performer = "Dvae"

        assert mock_karaoke.rename_singer("Dvae", "Davey") == "renamed"
        assert mock_karaoke.queue_manager.queue[0]["user"] == "Davey"
        assert mock_karaoke.playback_controller.now_playing_user == "Davey"
        assert mock_karaoke.play_history._current_performer == "Davey"
        mock_karaoke.singer_manager.rename.assert_called_once_with("Dvae", "Davey")

    def test_nothing_owned_is_adoption(self, mock_karaoke):
        assert mock_karaoke.rename_singer("Dvae", "Davey") == "adopt"
        mock_karaoke.singer_manager.rename.assert_not_called()

    def test_a_taken_name_with_data_is_refused(self, mock_karaoke):
        mock_karaoke.singer_manager.find.side_effect = lambda n: (
            self._row(1, "Dvae") if n.lower() == "dvae" else self._row(2, "Dave")
        )
        mock_karaoke.queue_manager.enqueue("/songs/s1---abc.mp4", "Dvae")
        assert mock_karaoke.rename_singer("Dvae", "Dave") == "taken"
        # Refused before anything moves.
        assert mock_karaoke.queue_manager.queue[0]["user"] == "Dvae"
        mock_karaoke.singer_manager.rename.assert_not_called()

    def test_an_empty_name_onto_an_existing_one_just_adopts(self, mock_karaoke):
        # old owns nothing, new exists: taking the existing identity, not a merge.
        mock_karaoke.singer_manager.find.side_effect = lambda n: (
            self._row(2, "Dave") if n.lower() == "dave" else None
        )
        assert mock_karaoke.rename_singer("Dvae", "Dave") == "adopt"
        mock_karaoke.singer_manager.rename.assert_not_called()

    def test_a_placeholder_name_is_reserved(self, mock_karaoke):
        assert mock_karaoke.rename_singer("Dvae", "Pikaraoke") == "reserved"
        assert mock_karaoke.rename_singer("Randomizer", "Davey") == "reserved"

    def test_a_change_of_casing_renames_the_row(self, mock_karaoke):
        mock_karaoke.singer_manager.find.side_effect = lambda n: (
            self._row(1, "dave") if n.lower() == "dave" else None
        )
        mock_karaoke.queue_manager.enqueue("/songs/s1---abc.mp4", "dave")
        assert mock_karaoke.rename_singer("dave", "Dave") == "renamed"
        assert mock_karaoke.queue_manager.queue[0]["user"] == "Dave"
        mock_karaoke.singer_manager.rename.assert_called_once_with("dave", "Dave")


class TestMergeSingers:
    """The admin merge, folding the loser's queue, screen and data into the survivor."""

    def test_a_merge_moves_the_queue_screen_and_data(self, mock_karaoke):
        mock_karaoke.singer_manager.merge.return_value = True
        mock_karaoke.queue_manager.enqueue("/songs/s1---abc.mp4", "Dvae")
        mock_karaoke.playback_controller.now_playing_user = "Dvae"
        mock_karaoke.play_history._current_performer = "Dvae"

        assert mock_karaoke.merge_singers("Dvae", "Dave") == "merged"
        assert mock_karaoke.queue_manager.queue[0]["user"] == "Dave"
        assert mock_karaoke.playback_controller.now_playing_user == "Dave"
        assert mock_karaoke.play_history._current_performer == "Dave"
        mock_karaoke.singer_manager.merge.assert_called_once_with("Dvae", "Dave")

    def test_a_refused_merge_moves_nothing(self, mock_karaoke):
        mock_karaoke.singer_manager.merge.return_value = False
        mock_karaoke.queue_manager.enqueue("/songs/s1---abc.mp4", "Dvae")
        assert mock_karaoke.merge_singers("Ghost", "Dave") == "unknown"
        assert mock_karaoke.queue_manager.queue[0]["user"] == "Dvae"

    def test_a_placeholder_is_reserved(self, mock_karaoke):
        assert mock_karaoke.merge_singers("Dvae", "Pikaraoke") == "reserved"
        assert mock_karaoke.merge_singers("Randomizer", "Dave") == "reserved"
        mock_karaoke.singer_manager.merge.assert_not_called()


class TestDeleteSinger:
    """The admin delete, erasing a singer and their plays in one act."""

    def test_a_delete_clears_the_plays_then_removes_the_row(self, mock_karaoke):
        mock_karaoke.singer_manager.find.return_value = {"id": 7, "name": "Dave"}
        mock_karaoke.singer_manager.delete_singer.return_value = True

        assert mock_karaoke.delete_singer("Dave") is True
        # The plays go first, then the row -- the foreign key forbids the reverse.
        assert mock_karaoke.play_history.cleared_singer_plays == 7
        mock_karaoke.singer_manager.delete_singer.assert_called_once_with("Dave")

    def test_an_unknown_singer_touches_nothing(self, mock_karaoke):
        mock_karaoke.singer_manager.find.return_value = None
        assert mock_karaoke.delete_singer("Ghost") is False
        assert mock_karaoke.play_history.cleared_singer_plays is None
        mock_karaoke.singer_manager.delete_singer.assert_not_called()

    def test_a_placeholder_is_refused_before_its_plays_are_cleared(self, mock_karaoke):
        # Randomizer and Pikaraoke have plays of their own; the refusal has to come
        # before clear_singer_plays, or their history would be wiped regardless.
        assert mock_karaoke.delete_singer("Randomizer") is False
        assert mock_karaoke.delete_singer("Pikaraoke") is False
        assert mock_karaoke.play_history.cleared_singer_plays is None
        mock_karaoke.singer_manager.find.assert_not_called()
        mock_karaoke.singer_manager.delete_singer.assert_not_called()


def test_countdown_follows_delay(mock_karaoke, monkeypatch):
    from unittest.mock import Mock

    k = mock_karaoke
    k.queue_manager.enqueue("/songs/test.mp4", "Singer")
    monkeypatch.setattr(k, "socketio", Mock())
    monkeypatch.setattr(k, "handle_run_loop", Mock())
    k._wait_for_next_song(0)
    k.socketio.emit.assert_not_called()
    k._wait_for_next_song(5)
    assert [c.args[1] for c in k.socketio.emit.call_args_list] == [5, 4, 3, 2, 1, 0]
    assert k.handle_run_loop.call_count * k.loop_interval == 5000
