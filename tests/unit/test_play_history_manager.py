"""Unit tests for PlayHistoryManager."""

from datetime import datetime, timezone

import pytest

from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.play_history_manager import STALE_SESSION_HOURS, PlayHistoryManager
from pikaraoke.lib.singer_manager import SingerManager


@pytest.fixture
def db(tmp_path):
    d = KaraokeDatabase(str(tmp_path / "test.db"))
    yield d
    d.close()


@pytest.fixture
def events():
    return EventSystem()


@pytest.fixture
def history(db, events):
    return PlayHistoryManager(db=db, events=events, singers=SingerManager(db, events, lambda p: p))


@pytest.fixture
def sing(history, events):
    """Record a play and sing it through.

    Every reporting surface counts performances rather than starts, so a test
    about what gets counted has to finish the song. record_play() alone leaves
    the row unresolved, which reads as "playing right now".
    """

    def _sing(song_id, youtube_id, performer, title):
        history.record_play(song_id, youtube_id, performer, title)
        events.emit("song_ended", "complete")

    return _sing


@pytest.fixture
def song_id(db):
    """A song in the library, for plays to point at."""
    db.insert_songs([{"file_path": "/songs/a.mp4", "youtube_id": None, "format": "mp4"}])
    return db.get_song_identity("/songs/a.mp4")[0]


class TestSessions:
    def test_no_current_session_initially(self, history):
        assert history.get_current_session() is None

    def test_start_session_returns_uuid(self, history):
        session_uuid = history.start_session("Friday Night")
        assert history.get_current_session()["uuid"] == session_uuid

    def test_start_session_strips_the_name(self, history):
        history.start_session("  Friday Night  ")
        assert history.get_current_session()["name"] == "Friday Night"

    def test_start_session_stores_a_blank_name_as_unnamed(self, history):
        """An empty label would render as a blank row rather than "Session 45"."""
        history.start_session("   ")
        assert history.get_current_session()["name"] is None

    def test_start_session_with_no_name_stays_unnamed(self, history):
        """The auto-start on first play, which must not surface on the splash."""
        history.start_session()
        assert history.get_current_session()["name"] is None

    def test_end_session_clears_current(self, history):
        history.start_session()
        history.end_session()
        assert history.get_current_session() is None

    def test_end_session_with_none_active_is_noop(self, history):
        history.end_session()
        assert history.get_current_session() is None

    def test_starting_a_session_closes_the_open_one(self, history):
        first = history.start_session("First")
        second = history.start_session("Second")

        assert history.get_current_session()["uuid"] == second
        ended = [s for s in history.get_sessions() if s["uuid"] == first][0]
        assert ended["ended_at"] is not None

    def test_rename_session(self, history):
        session_uuid = history.start_session()
        assert history.rename_session(session_uuid, "Saturday") is True
        assert history.get_current_session()["name"] == "Saturday"

    def test_rename_unknown_session(self, history):
        assert history.rename_session("no-such-uuid", "Nope") is False

    @pytest.mark.parametrize("name", ["", "   ", "\t\n"])
    def test_rename_to_blank_stores_no_name(self, history, name):
        """A blank name must land as NULL, matching start_session.

        Stored verbatim it would be truthy wherever the name is read, rendering
        an empty session ribbon rather than none at all.
        """
        session_uuid = history.start_session("Saturday")

        assert history.rename_session(session_uuid, name) is True
        assert history.get_current_session_name() is None

    def test_rename_trims_surrounding_whitespace(self, history):
        session_uuid = history.start_session()
        history.rename_session(session_uuid, "  Saturday  ")
        assert history.get_current_session_name() == "Saturday"

    def test_get_sessions_includes_play_counts(self, history, sing, song_id):
        """Performances, not attempts: the count matches what the rankings count."""
        history.start_session("Night One")
        sing(song_id, None, "Alice", "A Song")
        sing(song_id, None, "Bob", "A Song")

        sessions = history.get_sessions()
        assert len(sessions) == 1
        assert sessions[0]["name"] == "Night One"
        assert sessions[0]["play_count"] == 2

    def test_get_sessions_counts_zero_for_empty_session(self, history):
        history.start_session("Quiet Night")
        assert history.get_sessions()[0]["play_count"] == 0

    def test_get_sessions_exposes_id(self, history):
        """The UI labels an auto-started session by number, so id has to come back."""
        history.start_session()
        assert history.get_sessions(include_unnamed=True)[0]["id"] is not None


class TestSessionPaging:
    """The session list pages. Without it older sessions could never be viewed
    or deleted, yet would still count towards the rankings."""

    @pytest.fixture
    def many_sessions(self, history):
        for n in range(1, 13):
            history.start_session(f"Night {n}")
        return 12

    def test_count_sessions(self, history, many_sessions):
        assert history.count_sessions() == many_sessions

    def test_count_sessions_is_zero_initially(self, history):
        assert history.count_sessions() == 0

    def test_first_page_is_the_newest(self, history, many_sessions):
        sessions = history.get_sessions(limit=5)
        assert [s["name"] for s in sessions] == [f"Night {n}" for n in range(12, 7, -1)]

    def test_offset_walks_back_through_older_sessions(self, history, many_sessions):
        assert [s["name"] for s in history.get_sessions(limit=5, offset=5)] == [
            f"Night {n}" for n in range(7, 2, -1)
        ]

    def test_last_page_is_short(self, history, many_sessions):
        assert [s["name"] for s in history.get_sessions(limit=5, offset=10)] == [
            "Night 2",
            "Night 1",
        ]

    def test_every_session_is_reachable_by_paging(self, history, many_sessions):
        seen = []
        for offset in range(0, many_sessions, 5):
            seen += [s["name"] for s in history.get_sessions(limit=5, offset=offset)]
        assert sorted(seen) == sorted(f"Night {n}" for n in range(1, 13))

    def test_past_the_end_is_empty(self, history, many_sessions):
        assert history.get_sessions(limit=5, offset=99) == []


class TestActivateSession:
    """Ending a session is otherwise one-way; a mis-clicked End would strand
    the rest of the night in a separate auto-started session."""

    def test_reopens_an_ended_session(self, history):
        session_uuid = history.start_session("Friday Night")
        history.end_session()

        assert history.activate_session(session_uuid) is True
        assert history.get_current_session()["uuid"] == session_uuid

    def test_closes_the_previously_open_session(self, history):
        first = history.start_session("First")
        second = history.start_session("Second")

        history.activate_session(first)

        assert history.get_current_session()["uuid"] == first
        ended = [s for s in history.get_sessions() if s["uuid"] == second][0]
        assert ended["ended_at"] is not None

    def test_never_leaves_two_sessions_open(self, db, history):
        first = history.start_session("First")
        history.start_session("Second")
        history.activate_session(first)

        open_sessions = db.query("SELECT * FROM sessions WHERE ended_at IS NULL")
        assert len(open_sessions) == 1

    def test_new_plays_land_in_the_reactivated_session(self, history, song_id):
        first = history.start_session("First")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Second")
        history.record_play(song_id, None, "Bob", "A Song")

        history.activate_session(first)
        history.record_play(song_id, None, "Dave", "A Song")

        assert [p["performer"] for p in history.get_plays(first)] == ["Dave", "Alice"]

    def test_activating_the_active_session_keeps_it_active(self, history):
        session_uuid = history.start_session("Friday Night")

        assert history.activate_session(session_uuid) is True
        assert history.get_current_session()["uuid"] == session_uuid

    def test_unknown_session(self, history):
        history.start_session("Friday Night")

        assert history.activate_session("no-such-uuid") is False
        # The open session must survive a failed activate.
        assert history.get_current_session() is not None


class TestRecordPlay:
    def test_auto_starts_session_when_none_active(self, history, sing, song_id):
        """Unnamed, so a household that never uses sessions never sees one."""
        sing(song_id, None, "Alice", "A Song")

        session = history.get_current_session()
        assert session is not None
        assert session["name"] is None
        assert history.get_sessions(include_unnamed=True)[0]["play_count"] == 1

    def test_reuses_the_active_session(self, history, song_id):
        session_uuid = history.start_session("Night One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert history.get_current_session()["uuid"] == session_uuid
        assert len(history.get_sessions()) == 1

    def test_auto_started_session_can_be_renamed_afterwards(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        session_uuid = history.get_current_session()["uuid"]

        history.rename_session(session_uuid, "The Night We Forgot To Start")

        assert history.get_current_session()["name"] == "The Night We Forgot To Start"

    def test_records_performer_and_song(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")

        play = history.get_plays()[0]
        assert play["performer"] == "Alice"
        assert play["song"] == "A Song"

    def test_song_id_may_be_none(self, history):
        history.record_play(None, None, "Alice", "A Song")

        play = history.get_plays()[0]
        assert play["song"] == "A Song"
        assert play["performer"] == "Alice"

    def test_title_survives_the_song_leaving_the_library(self, db, history, song_id):
        """The whole point of storing the title rather than joining for it."""
        history.record_play(song_id, None, "Alice", "A Song")

        db.delete_by_path("/songs/a.mp4")

        play = history.get_plays()[0]
        assert play["song"] == "A Song"
        assert play["performer"] == "Alice"


class TestStaleSessionRollover:
    """A night ends when the singing stops, not when the host remembers.

    Nothing else closes a session on its own, so without this an install's
    entire history lands in the one session record_play() auto-started.
    """

    @staticmethod
    def _make_stale(db, hours=STALE_SESSION_HOURS + 1):
        """Age the open session and its plays past the rollover window."""
        stale = f"-{hours} hours"
        db.execute(
            "UPDATE plays SET played_at = datetime('now', ?) "
            "WHERE session_id = (SELECT id FROM sessions WHERE ended_at IS NULL)",
            (stale,),
        )
        db.execute(
            "UPDATE sessions SET started_at = datetime('now', ?) WHERE ended_at IS NULL",
            (stale,),
        )

    def test_idle_unnamed_session_is_replaced(self, db, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        first = history.get_current_session()["uuid"]
        self._make_stale(db)

        history.record_play(song_id, None, "Bob", "A Song")

        assert history.get_current_session()["uuid"] != first
        assert len(history.get_sessions(include_unnamed=True)) == 2

    def test_the_replacement_is_unnamed_too(self, db, history, song_id):
        """It is still the invisible session; only its bounds have changed."""
        history.record_play(song_id, None, "Alice", "A Song")
        self._make_stale(db)

        history.record_play(song_id, None, "Bob", "A Song")

        assert history.get_current_session()["name"] is None

    def test_recent_unnamed_session_is_reused(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        session_uuid = history.get_current_session()["uuid"]

        history.record_play(song_id, None, "Bob", "A Song")

        assert history.get_current_session()["uuid"] == session_uuid
        assert len(history.get_sessions(include_unnamed=True)) == 1

    def test_a_named_session_is_never_rolled_over(self, db, history, song_id):
        """The one that would quietly destroy a host's night."""
        session_uuid = history.start_session("Friday")
        history.record_play(song_id, None, "Alice", "A Song")
        self._make_stale(db, hours=24 * 7)

        history.record_play(song_id, None, "Bob", "A Song")

        assert history.get_current_session()["uuid"] == session_uuid
        assert history.get_current_session()["name"] == "Friday"
        assert len(history.get_sessions(include_unnamed=True)) == 1

    def test_the_closed_session_keeps_its_plays(self, db, history, sing, song_id):
        """Rollover draws a boundary; it never moves history across one."""
        sing(song_id, None, "Alice", "A Song")
        self._make_stale(db)

        sing(song_id, None, "Bob", "A Song")

        counts = [s["play_count"] for s in history.get_sessions(include_unnamed=True)]
        assert sorted(counts) == [1, 1]

    def test_ended_at_is_backdated_to_the_last_play(self, db, history, song_id):
        """Stamping now would invent a session spanning the silence."""
        history.record_play(song_id, None, "Alice", "A Song")
        self._make_stale(db)

        history.record_play(song_id, None, "Bob", "A Song")

        closed = db.query("SELECT id, ended_at FROM sessions WHERE ended_at IS NOT NULL")[0]
        last_play = db.query(
            "SELECT MAX(played_at) AS at FROM plays WHERE session_id = ?", (closed["id"],)
        )[0]
        assert closed["ended_at"] == last_play["at"]

    def test_a_session_with_no_plays_falls_back_to_started_at(self, db, history, song_id):
        """MAX(played_at) is NULL here, and NULL would compare its way out of it."""
        history.start_session()
        self._make_stale(db)

        history.record_play(song_id, None, "Alice", "A Song")

        assert len(history.get_sessions(include_unnamed=True)) == 2
        closed = db.query("SELECT started_at, ended_at FROM sessions WHERE ended_at IS NOT NULL")[0]
        assert closed["ended_at"] == closed["started_at"]

    def test_a_transpose_after_a_long_gap_does_not_split_the_performance(
        self, db, history, events, song_id
    ):
        """The restart is the same performance, so it must not begin a night."""
        history.record_play(song_id, None, "Alice", "A Song")
        session_uuid = history.get_current_session()["uuid"]
        self._make_stale(db)

        events.emit("song_ended", "transpose")
        history.record_play(song_id, None, "Alice", "A Song")  # restarts in the new key

        assert history.get_current_session()["uuid"] == session_uuid
        assert len(history.get_sessions(include_unnamed=True)) == 1


class TestCompleted:
    def test_still_playing_before_song_ends(self, history, song_id):
        """has_ended is what the log renders as "Playing" rather than "Skipped"."""
        history.record_play(song_id, None, "Alice", "A Song")

        play = history.get_plays(include_skipped=True)[0]
        assert play["has_ended"] == 0
        assert play["completed"] == 0

    def test_has_ended_once_the_song_finishes(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")
        assert history.get_plays(include_skipped=True)[0]["has_ended"] == 1

    def test_completed_on_complete_reason(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "complete")
        assert history.get_plays(include_skipped=True)[0]["completed"] == 1

    @pytest.mark.parametrize("reason", ["skip", "timeout", None])
    def test_not_completed_on_other_reasons(self, history, events, song_id, reason):
        """The regression that would make `completed` a constant 1 and useless."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", reason)
        assert history.get_plays(include_skipped=True)[0]["completed"] == 0

    def test_completed_when_the_early_end_was_sung(self, history, events, song_id):
        """A skip past the threshold reaches here as sung, and counts."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip", True)
        assert history.get_plays(include_skipped=True)[0]["completed"] == 1

    def test_a_sung_near_end_skip_takes_a_turn(self, history, events, song_id):
        """So the fair queue stops re-serving a singer who skipped the outro."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip", True)
        assert history.get_turns_taken() == {"alice": 1}

    def test_song_ended_with_nothing_tracked_is_noop(self, history, events):
        events.emit("song_ended", "complete")
        assert history.get_plays(include_skipped=True) == []

    def test_second_song_ended_does_not_complete_the_previous_play(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")
        events.emit("song_ended", "complete")

        assert history.get_plays(include_skipped=True)[0]["completed"] == 0


class TestTranspose:
    """Transposing re-queues the same song and ends the stream, but the person
    is still mid-performance. Logging that as a second play would let one
    transpose inflate both Top songs and Top performers."""

    def test_transpose_does_not_log_a_second_play(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        history.record_play(song_id, None, "Alice", "A Song")  # restarts in the new key
        events.emit("song_ended", "complete")

        assert len(history.get_plays()) == 1
        assert history.get_top_songs()[0]["play_count"] == 1

    def test_recue_restart_does_not_log_a_second_play(self, history, events, song_id):
        """A re-cue restart (autoplay off) holds the open play like a transpose."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "restart")
        history.record_play(song_id, None, "Alice", "A Song")  # restarts on manual Play
        events.emit("song_ended", "complete")

        assert len(history.get_plays()) == 1
        assert history.get_top_songs()[0]["play_count"] == 1

    def test_transpose_keeps_the_play_resolvable(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "complete")

        plays = history.get_plays(include_skipped=True)
        assert len(plays) == 1
        assert plays[0]["completed"] == 1

    def test_transpose_then_skip_is_not_completed(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")

        assert [p["completed"] for p in history.get_plays(include_skipped=True)] == [0]

    def test_repeated_transposes_still_log_one_play(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        for _ in range(3):
            events.emit("song_ended", "transpose")
            history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "complete")

        assert len(history.get_plays(include_skipped=True)) == 1

    def test_a_different_song_after_a_transpose_is_still_logged(self, db, history, events, song_id):
        """The restart may never arrive; a stale resume must not swallow it."""
        db.insert_songs([{"file_path": "/songs/b.mp4", "youtube_id": None, "format": "mp4"}])
        other = db.get_song_identity("/songs/b.mp4")[0]

        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        history.record_play(other, None, "Bob", "A Song")

        assert [p["performer"] for p in history.get_plays(include_skipped=True)] == ["Bob", "Alice"]

    def test_same_song_by_another_performer_is_still_logged(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        history.record_play(song_id, None, "Bob", "A Song")

        assert [p["performer"] for p in history.get_plays(include_skipped=True)] == ["Bob", "Alice"]

    def test_transpose_that_fails_to_restart_resolves_on_the_next_ending(
        self, history, events, song_id
    ):
        """A failed restart emits song_ended(timeout); the play must not stay open."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "transpose")
        events.emit("song_ended", "timeout")

        assert history._current_play_id is None
        assert [p["completed"] for p in history.get_plays(include_skipped=True)] == [0]


class TestLocalTimes:
    """Stored UTC so ordering survives a daylight-saving rollback, but shown as
    wall-clock time. These assertions are only meaningful off UTC, which is
    exactly where the bug showed up."""

    @staticmethod
    def _drift(timestamp: str, reference: datetime) -> float:
        """Seconds between a stored timestamp string and a reference time."""
        parsed = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
        return abs((parsed - reference).total_seconds())

    def _seconds_from_now(self, timestamp: str) -> float:
        return self._drift(timestamp, datetime.now())

    def test_stored_as_utc(self, db, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        stored = db.query("SELECT played_at FROM plays")[0][0]
        assert self._drift(stored, datetime.now(timezone.utc).replace(tzinfo=None)) < 60

    def test_plays_are_returned_local(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        assert self._seconds_from_now(history.get_plays()[0]["played_at"]) < 60

    def test_sessions_are_returned_local(self, history):
        history.start_session("Friday Night")
        assert self._seconds_from_now(history.get_sessions()[0]["started_at"]) < 60
        assert self._seconds_from_now(history.get_current_session()["started_at"]) < 60

    def test_ended_at_is_returned_local(self, history):
        history.start_session("Friday Night")
        history.end_session()
        assert self._seconds_from_now(history.get_sessions()[0]["ended_at"]) < 60

    def test_singers_last_played_is_local(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        assert self._seconds_from_now(history.get_singers()[0]["last_played"]) < 60

    def test_export_is_local(self, history, sing, song_id):
        session_uuid = history.start_session("One")
        sing(song_id, None, "Alice", "A Song")
        assert self._seconds_from_now(history.export_plays(session_uuid)[0]["played_at"]) < 60

    def test_ordering_uses_stored_utc(self, db, history, song_id):
        """Ordering must key off the raw column, not the converted one."""
        history.start_session("One")
        for performer in ["First", "Second", "Third"]:
            history.record_play(song_id, None, performer, "A Song")
        # Force distinct stored times to prove ORDER BY is on the real column.
        ids = [row[0] for row in db.query("SELECT id FROM plays ORDER BY id")]
        for offset, play_id in enumerate(ids):
            db.execute(
                "UPDATE plays SET played_at = datetime('2026-03-06 10:00:00', ?) WHERE id = ?",
                (f"+{offset} hours", play_id),
            )
        assert [p["performer"] for p in history.get_plays()] == ["Third", "Second", "First"]


class TestCurrentPlayId:
    def test_none_when_nothing_playing(self, history):
        assert history._current_play_id is None

    def test_set_while_playing(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        assert history._current_play_id == history.get_plays()[0]["id"]

    def test_cleared_once_the_song_ends(self, history, events, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "complete")
        assert history._current_play_id is None


class TestGetSingers:
    def test_empty_when_nothing_played(self, history):
        assert history.get_singers() == []

    def test_counts_per_performer(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        singers = history.get_singers()
        assert [(s["performer"], s["play_count"]) for s in singers] == [("Alice", 2), ("Bob", 1)]

    def test_groups_casing_variants_as_one_performer(self, history, song_id):
        history.record_play(song_id, None, "Mike", "A Song")
        history.record_play(song_id, None, "mike", "A Song")
        history.record_play(song_id, None, "MIKE", "A Song")

        singers = history.get_singers()
        assert len(singers) == 1
        assert singers[0]["play_count"] == 3

    def test_uses_most_recent_casing(self, history, song_id):
        history.record_play(song_id, None, "mike", "A Song")
        history.record_play(song_id, None, "Mike", "A Song")

        assert history.get_singers()[0]["performer"] == "Mike"

    def test_scoped_to_a_session(self, history, song_id):
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        second = history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert [s["performer"] for s in history.get_singers(first)] == ["Alice"]
        assert [(s["performer"], s["play_count"]) for s in history.get_singers(second)] == [
            ("Bob", 2)
        ]
        # Unscoped still means everyone, which is what the autocomplete uses.
        assert {s["performer"] for s in history.get_singers()} == {"Alice", "Bob"}

    def test_scoped_to_a_session_with_no_plays(self, history):
        session_uuid = history.start_session("Quiet Night")
        assert history.get_singers(session_uuid) == []

    def test_scoped_groups_casing_variants(self, history, song_id):
        session_uuid = history.start_session("One")
        history.record_play(song_id, None, "Mike", "A Song")
        history.record_play(song_id, None, "mike", "A Song")

        singers = history.get_singers(session_uuid)
        assert len(singers) == 1
        assert singers[0]["play_count"] == 2

    def test_limit_keeps_the_most_active(self, history, song_id):
        """The cap must select the busiest performers, not an arbitrary slice."""
        for performer, plays in [("Quiet", 1), ("Busy", 3), ("Middling", 2)]:
            for _ in range(plays):
                history.record_play(song_id, None, performer, "A Song")

        assert [(s["performer"], s["play_count"]) for s in history.get_singers(limit=2)] == [
            ("Busy", 3),
            ("Middling", 2),
        ]

    def test_limit_counts_performers_not_plays(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert len(history.get_singers(limit=1)) == 1

    def test_limit_above_the_performer_count_returns_everyone(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert len(history.get_singers(limit=50)) == 2

    def test_capped_ranking_shows_the_latest_casing(self, history, song_id):
        """A later casing of a name wins, and survives the cap being applied."""
        history.record_play(song_id, None, "mike", "A Song")
        history.record_play(song_id, None, "Mike", "A Song")

        assert history.get_singers(limit=1)[0]["performer"] == "Mike"

    def test_limit_applies_within_a_session_scope(self, history, song_id):
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert [s["performer"] for s in history.get_singers(first, limit=5)] == ["Alice"]


class TestGetTurnsTaken:
    def test_empty_when_nothing_played(self, history):
        assert history.get_turns_taken() == {}

    def test_counts_songs_sung_through(self, history, sing, song_id):
        sing(song_id, None, "Alice", "A Song")
        sing(song_id, None, "Alice", "A Song")
        sing(song_id, None, "Bob", "A Song")

        assert history.get_turns_taken() == {"alice": 2, "bob": 1}

    def test_excludes_skipped_songs(self, history, events, sing, song_id):
        sing(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")

        assert history.get_turns_taken() == {"alice": 1}

    def test_excludes_the_song_still_playing(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")

        assert history.get_turns_taken() == {}

    def test_folds_casing_variants_into_one_singer(self, history, sing, song_id):
        sing(song_id, None, "Mike", "A Song")
        sing(song_id, None, "mike", "A Song")

        assert history.get_turns_taken() == {"mike": 2}

    def test_scoped_to_the_active_session(self, history, sing, song_id):
        sing(song_id, None, "Alice", "A Song")
        history.start_session("Tonight")
        sing(song_id, None, "Bob", "A Song")

        assert history.get_turns_taken() == {"bob": 1}

    def test_empty_when_no_session_is_open(self, history, sing, song_id):
        sing(song_id, None, "Alice", "A Song")
        history.end_session()

        assert history.get_turns_taken() == {}


class TestGetTopSongs:
    def test_empty_when_nothing_played(self, history):
        assert history.get_top_songs() == []

    def test_ranks_by_play_count(self, sing, db, history, song_id):
        sing(song_id, None, "Alice", "Popular Song")
        sing(song_id, None, "Bob", "Popular Song")
        sing(song_id, None, "Alice", "Rare Song")

        top = history.get_top_songs()
        assert [(s["song"], s["play_count"]) for s in top] == [
            ("Popular Song", 2),
            ("Rare Song", 1),
        ]

    def test_respects_limit(self, sing, history, song_id):
        for i in range(5):
            sing(song_id, None, "Alice", f"Song {i}")

        assert len(history.get_top_songs(limit=3)) == 3

    def test_scopes_to_one_session(self, sing, history, song_id):
        """The rankings page filters to the night in progress."""
        first = history.start_session("One")
        sing(song_id, None, "Alice", "Old Favourite")
        history.start_session("Two")
        sing(song_id, None, "Bob", "Tonight's Song")

        assert [s["song"] for s in history.get_top_songs(session_uuid=first)] == ["Old Favourite"]

    def test_counts_one_song_under_either_casing(self, sing, history, song_id):
        """Matching the play log, which is case-insensitive about titles too."""
        sing(song_id, None, "Alice", "A Song")
        sing(song_id, None, "Bob", "a song")

        assert history.get_top_songs()[0]["play_count"] == 2

    def test_counts_plays_whose_song_left_the_library(self, sing, history, song_id, db):
        """The whole reason song_title is stored: a deleted song keeps its history.

        song_id goes NULL on delete, so ranking on the join would drop exactly
        the plays this column exists to preserve.
        """
        sing(song_id, None, "Alice", "A Song")
        db.delete_by_path("/songs/a.mp4")

        assert history.get_top_songs() == [
            {"song": "A Song", "youtube_id": None, "play_count": 1, "file_path": None},
        ]

    def test_counts_one_song_across_a_library_rebuild(self, sing, history, song_id, db):
        """Nuking the library and rescanning it must not fork every song in two.

        The re-added song gets a fresh row id, so a key built on song_id would
        put the plays either side of the rebuild into separate rankings.
        """
        sing(song_id, None, "Alice", "A Song")
        db.delete_by_path("/songs/a.mp4")
        db.insert_songs([{"file_path": "/songs/a.mp4", "youtube_id": None, "format": "mp4"}])
        readded = db.get_song_identity("/songs/a.mp4")[0]
        sing(readded, None, "Bob", "A Song")

        assert readded != song_id
        assert history.get_top_songs() == [
            {"song": "A Song", "youtube_id": None, "play_count": 2, "file_path": "/songs/a.mp4"},
        ]

    def test_carries_the_path_a_song_can_be_requeued_from(self, sing, history, song_id):
        """The chart offers each song back to the queue, which needs its path."""
        sing(song_id, None, "Alice", "A Song")

        assert history.get_top_songs()[0]["file_path"] == "/songs/a.mp4"

    def test_youtube_songs_count_as_one_across_a_retitle(self, sing, history, song_id):
        """The id identifies the video, so it outranks whatever it was called."""
        sing(song_id, "dQw4w9WgXcQ", "Alice", "Never Gonna Give You Up")
        sing(song_id, "dQw4w9WgXcQ", "Bob", "Rick Astley - Never Gonna Give You Up")

        top = history.get_top_songs()
        assert len(top) == 1
        assert top[0]["play_count"] == 2
        # Labelled with the most recent title, so a renamed song reads currently.
        assert top[0]["song"] == "Rick Astley - Never Gonna Give You Up"

    def test_different_videos_are_never_merged_by_title(self, sing, history, song_id):
        """Covers and live versions share titles constantly."""
        sing(song_id, "aaaaaaaaaaa", "Alice", "Hallelujah")
        sing(song_id, "bbbbbbbbbbb", "Bob", "Hallelujah")

        assert [s["play_count"] for s in history.get_top_songs()] == [1, 1]


class TestSongRenamed:
    """A local rip has no YouTube id, so it is identified by its title. A rename
    has to carry its plays over or the song ranks twice."""

    def test_rename_merges_the_plays_of_a_local_rip(self, sing, history, events, song_id):
        sing(song_id, None, "Alice", "Old Name")
        events.emit("song_renamed", song_id, "New Name")
        sing(song_id, None, "Bob", "New Name")

        assert history.get_top_songs() == [
            {"song": "New Name", "youtube_id": None, "play_count": 2, "file_path": "/songs/a.mp4"},
        ]

    def test_rename_updates_the_play_log(self, sing, history, events, song_id):
        sing(song_id, None, "Alice", "Old Name")
        events.emit("song_renamed", song_id, "New Name")

        assert history.get_plays()[0]["song"] == "New Name"

    def test_rename_leaves_other_songs_alone(self, sing, history, events, song_id, db):
        db.insert_songs([{"file_path": "/songs/b.mp4", "youtube_id": None, "format": "mp4"}])
        other = db.get_song_identity("/songs/b.mp4")[0]
        sing(song_id, None, "Alice", "A Song")
        sing(other, None, "Bob", "Another Song")

        events.emit("song_renamed", song_id, "Renamed")

        assert {s["song"] for s in history.get_top_songs()} == {"Renamed", "Another Song"}

    def test_rename_does_not_touch_plays_of_a_deleted_song(
        self, sing, history, events, song_id, db
    ):
        """Their song_id is NULL, so they keep the title they were sung under."""
        sing(song_id, None, "Alice", "A Song")
        db.delete_by_path("/songs/a.mp4")

        events.emit("song_renamed", song_id, "Renamed")

        assert history.get_plays()[0]["song"] == "A Song"


class TestOrphanedPlays:
    """An unresolved play means "singing right now", which can only be true of
    the process that wrote it. A crash or restart must not leave a song showing
    as playing for ever."""

    def test_startup_closes_a_play_left_open(self, db, events, song_id):
        first = PlayHistoryManager(
            db=db, events=events, singers=SingerManager(db, events, lambda p: p)
        )
        first.record_play(song_id, None, "Alice", "A Song")
        assert first.get_plays()[0]["has_ended"] == 0

        events2 = EventSystem()
        restarted = PlayHistoryManager(
            db=db, events=events2, singers=SingerManager(db, events2, lambda p: p)
        )

        # Marked the same way as a skip, so reaching it takes the same opt-in.
        play = restarted.get_plays(include_skipped=True)[0]
        assert play["has_ended"] == 1
        # Cut short rather than sung through, so it reads as skipped.
        assert play["completed"] == 0

    def test_startup_leaves_resolved_plays_alone(self, db, events, song_id):
        first = PlayHistoryManager(
            db=db, events=events, singers=SingerManager(db, events, lambda p: p)
        )
        first.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "complete")
        before = first.get_plays()[0]

        events2 = EventSystem()
        restarted = PlayHistoryManager(
            db=db, events=events2, singers=SingerManager(db, events2, lambda p: p)
        )

        after = restarted.get_plays()[0]
        assert after["completed"] == 1
        assert after["played_at"] == before["played_at"]


class TestStartupBackfill:
    """Starting up must give a pre-singers history its singer rows, or the
    joins every report now runs would silently drop the unlinked plays."""

    def _legacy_play(self, db, performer):
        session_id = db.execute("INSERT INTO sessions (uuid) VALUES ('s1')").lastrowid
        db.execute(
            "INSERT INTO plays (session_id, song_title, performer) VALUES (?, 'A Song', ?)",
            (session_id, performer),
        )

    def test_startup_links_plays_recorded_before_singers_existed(self, db, events):
        self._legacy_play(db, "Beyonce")

        history = PlayHistoryManager(
            db=db, events=events, singers=SingerManager(db, events, lambda p: p)
        )

        # The join would hide an unlinked play, so its presence here is the proof.
        assert [p["performer"] for p in history.get_plays()] == ["Beyonce"]
        assert [s["performer"] for s in history.get_singers()] == ["Beyonce"]


def _room_manager(db, room):
    """A manager for one room, with its own event system as a server would have."""
    events = EventSystem()
    return PlayHistoryManager(
        db=db, events=events, singers=SingerManager(db, events, lambda p: p), room=room
    )


class TestRooms:
    """Several servers share one database, each carrying its own --room. Sessions
    are per-room; the library and singer identity stay venue-global."""

    def test_starting_one_rooms_night_leaves_the_others_open(self, db):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a.start_session("A night")
        b.start_session("B night")
        # Historically B's start closed every open session, A's included.
        assert a.get_current_session()["name"] == "A night"
        assert b.get_current_session()["name"] == "B night"

    def test_each_room_lists_and_counts_only_its_own_sessions(self, db):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a.start_session("A night")
        b.start_session("B night")
        assert [s["name"] for s in a.get_sessions()] == ["A night"]
        assert [s["name"] for s in b.get_sessions()] == ["B night"]
        assert a.count_sessions() == 1

    def test_a_play_lands_in_the_singing_rooms_reports(self, db, song_id):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a.record_play(song_id, None, "Alice", "A Song")
        a.events.emit("song_ended", "complete")
        b.record_play(song_id, None, "Bob", "B Song")
        b.events.emit("song_ended", "complete")
        assert [p["song"] for p in a.get_plays()] == ["A Song"]
        assert [p["song"] for p in b.get_plays()] == ["B Song"]
        assert a.count_plays() == 1
        assert [s["song"] for s in a.get_top_songs()] == ["A Song"]

    def test_rankings_are_per_room_but_the_name_directory_is_venue_wide(self, db, song_id):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a.record_play(song_id, None, "Alice", "A Song")
        a.events.emit("song_ended", "complete")
        b.record_play(song_id, None, "Bob", "B Song")
        b.events.emit("song_ended", "complete")
        # Rankings count what was sung in the room.
        assert [s["performer"] for s in a.get_singers(completed_only=True)] == ["Alice"]
        assert [s["performer"] for s in b.get_singers(completed_only=True)] == ["Bob"]
        # The queue's name autocomplete is a venue-wide directory of who sings here.
        assert {s["performer"] for s in a.get_singers()} == {"Alice", "Bob"}

    def test_one_room_cannot_rename_delete_or_clear_anothers_session(self, db):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a.start_session("A night")
        b_uuid = b.start_session("B night")
        assert a.rename_session(b_uuid, "hijack") is False
        assert a.delete_session(b_uuid) is False
        assert a.clear_session_plays(b_uuid) is False
        assert b.get_current_session()["name"] == "B night"

    def test_activating_a_cross_room_session_refuses_without_closing_its_own(self, db):
        a, b = _room_manager(db, "A"), _room_manager(db, "B")
        a_uuid = a.start_session("A night")
        b_uuid = b.start_session("B night")
        # The room-scoped check runs before _close_open_session, so A's own night
        # survives the refusal rather than being closed on the way to a no-op.
        assert a.activate_session(b_uuid) is False
        assert a.get_current_session()["uuid"] == a_uuid

    def test_a_restart_in_another_room_leaves_an_in_flight_play_open(self, db, song_id):
        a = _room_manager(db, "A")
        a.record_play(song_id, None, "Alice", "A Song")
        assert a.get_plays()[0]["has_ended"] == 0
        # Room B starting up closes only its own room's orphaned plays.
        _room_manager(db, "B")
        assert a.get_plays()[0]["has_ended"] == 0
        # A restart in the same room does close it.
        restarted_a = _room_manager(db, "A")
        assert restarted_a.get_plays(include_skipped=True)[0]["has_ended"] == 1

    def test_no_room_defaults_to_the_shared_room(self, db):
        explicit = _room_manager(db, "default")
        explicit.start_session("Tonight")
        events = EventSystem()
        no_room = PlayHistoryManager(
            db=db, events=events, singers=SingerManager(db, events, lambda p: p)
        )
        assert no_room.room == "default"
        assert no_room.get_current_session()["name"] == "Tonight"

    def test_room_matching_ignores_case(self, db):
        upper = _room_manager(db, "Lounge")
        upper.start_session("Tonight")
        # A second server spelling the room differently is the same room, so it
        # sees the open night rather than silently starting a parallel one.
        lower = _room_manager(db, "lounge")
        assert lower.get_current_session()["name"] == "Tonight"


class TestGetPlays:
    def test_newest_first(self, db, history):
        db.insert_songs(
            [
                {"file_path": "/songs/first.mp4", "youtube_id": None, "format": "mp4"},
                {"file_path": "/songs/second.mp4", "youtube_id": None, "format": "mp4"},
            ]
        )
        history.record_play(db.get_song_identity("/songs/first.mp4")[0], None, "Alice", "A Song")
        history.record_play(db.get_song_identity("/songs/second.mp4")[0], None, "Bob", "A Song")

        assert [p["performer"] for p in history.get_plays()] == ["Bob", "Alice"]

    def test_filters_by_session(self, history, song_id):
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        second = history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")

        assert [p["performer"] for p in history.get_plays(first)] == ["Alice"]
        assert [p["performer"] for p in history.get_plays(second)] == ["Bob"]
        assert len(history.get_plays()) == 2

    def test_pagination(self, history, song_id):
        for name in ["A", "B", "C", "D", "E"]:
            history.record_play(song_id, None, name, "A Song")

        page = history.get_plays(limit=2, offset=0)
        next_page = history.get_plays(limit=2, offset=2)

        assert len(page) == 2
        assert len(next_page) == 2
        assert {p["id"] for p in page}.isdisjoint({p["id"] for p in next_page})

    def test_count_plays(self, history, song_id):
        session_uuid = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")

        assert history.count_plays() == 2
        assert history.count_plays(session_uuid) == 1

    def test_filters_by_performer(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")

        assert [p["performer"] for p in history.get_plays(performer="Alice")] == ["Alice"]
        assert history.count_plays(performer="Alice") == 1

    def test_performer_filter_ignores_case(self, history, song_id):
        """get_singers() groups case-insensitively, so the rankings count "alice"
        and "Alice" as one person. Matching exactly here would show fewer plays
        than the chart the reader followed to get here."""
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "alice", "A Song")

        assert len(history.get_plays(performer="ALICE")) == 2
        assert history.count_plays(performer="ALICE") == 2

    def test_performer_and_session_filters_compose(self, history, song_id):
        """A performer linked from a chart scoped to one night lands on that
        night, not on everything they have ever sung."""
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Alice", "A Song")

        assert len(history.get_plays(first, performer="Alice")) == 1
        assert history.count_plays(first, performer="Alice") == 1

    def test_filters_by_song_title(self, history, song_id):
        """A local rip has no YouTube id and keys on its title, as _SONG_KEY does."""
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "Another Song")

        plays = history.get_plays(song="a song")

        assert [p["performer"] for p in plays] == ["Alice"]
        assert history.count_plays(song="a song") == 1

    def test_the_youtube_id_decides_which_song(self, history, song_id):
        """A library often holds several downloads of one popular song. They rank
        as separate rows, so a log opened from one must not show the other's
        plays -- the count would agree with neither."""
        history.record_play(song_id, "aaaaaaaaaaa", "Alice", "Bohemian Rhapsody")
        history.record_play(song_id, "bbbbbbbbbbb", "Bob", "Bohemian Rhapsody")

        plays = history.get_plays(song="Bohemian Rhapsody", youtube_id="aaaaaaaaaaa")

        assert [p["performer"] for p in plays] == ["Alice"]
        assert history.count_plays(song="Bohemian Rhapsody", youtube_id="aaaaaaaaaaa") == 1

    def test_a_title_filter_does_not_match_downloads_of_the_same_name(self, history, song_id):
        """The title-only branch is for songs with no id, so it must not sweep up
        a download that happens to share the title."""
        history.record_play(song_id, "aaaaaaaaaaa", "Alice", "Bohemian Rhapsody")
        history.record_play(song_id, None, "Bob", "Bohemian Rhapsody")

        plays = history.get_plays(song="Bohemian Rhapsody")

        assert [p["performer"] for p in plays] == ["Bob"]

    def test_carries_the_youtube_id_a_song_can_be_linked_by(self, history, song_id):
        """The log links each title to the rest of that song's plays, which needs
        the id that decides the match."""
        history.record_play(song_id, "aaaaaaaaaaa", "Alice", "A Song")

        assert history.get_plays()[0]["youtube_id"] == "aaaaaaaaaaa"

    def test_song_and_performer_filters_compose(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")
        history.record_play(song_id, None, "Alice", "Another Song")

        assert history.count_plays(performer="Alice", song="A Song") == 1

    def test_shows_skipped_songs_by_default(self, history, events, song_id):
        """This is the only surface that shows them at all, and a play cut short
        by a crash is marked the same way as one the singer abandoned."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")

        assert len(history.get_plays()) == 1
        assert history.count_plays() == 1

    def test_hides_skipped_songs_on_request(self, history, events, song_id):
        """The count has to agree, or the pager offers a page the log cannot fill."""
        history.record_play(song_id, None, "Alice", "A Song")
        events.emit("song_ended", "skip")

        assert history.get_plays(include_skipped=False) == []
        assert history.count_plays(include_skipped=False) == 0

    def test_carries_the_path_a_song_can_be_requeued_from(self, history, song_id):
        """The log offers each entry back to the queue, which needs its path."""
        history.record_play(song_id, None, "Alice", "A Song")

        assert history.get_plays()[0]["file_path"] == "/songs/a.mp4"

    def test_a_deleted_song_leaves_nothing_to_requeue(self, history, song_id, db):
        """The entry survives the song; the offer to queue it cannot."""
        history.record_play(song_id, None, "Alice", "A Song")
        db.delete_by_path("/songs/a.mp4")

        assert history.get_plays()[0]["file_path"] is None


class TestPlayLoggedEvent:
    """The play log and the session list re-read themselves on play_logged, so
    what matters is not that it fires but that the write has already landed when
    it does. A listener told early reads the row it was told about in its old
    state, and nothing further arrives to correct it."""

    def test_a_new_play_is_readable_when_it_is_announced(self, history, events, song_id):
        readable = []
        events.on("play_logged", lambda: readable.append(len(history.get_plays())))

        history.record_play(song_id, None, "Alice", "A Song")

        assert readable == [1]

    def test_an_ended_play_is_closed_when_it_is_announced(self, history, events, song_id):
        """has_ended is what the Status column reads: announced too early, a song
        that has finished goes on showing as still playing."""
        history.record_play(song_id, None, "Alice", "A Song")
        closed = []
        events.on("play_logged", lambda: closed.append(history.get_plays()[0]["has_ended"]))

        events.emit("song_ended", "complete")

        assert closed == [1]

    def test_a_transpose_announces_nothing(self, history, events, song_id):
        """The row is held open for the restart in the new key, so the log reads
        exactly as it did before."""
        history.record_play(song_id, None, "Alice", "A Song")
        announcements = []
        events.on("play_logged", lambda: announcements.append(1))

        events.emit("song_ended", "transpose")

        assert announcements == []


class TestPlaySorting:
    """The log is paged, so sorting must happen in SQL. The sort key comes from
    the client and is interpolated, so it has to be whitelisted."""

    @pytest.fixture
    def plays(self, db, history):
        db.insert_songs(
            [
                {"file_path": "/songs/Zebra.mp4", "youtube_id": None, "format": "mp4"},
                {"file_path": "/songs/apple.mp4", "youtube_id": None, "format": "mp4"},
            ]
        )
        zebra = db.get_song_identity("/songs/Zebra.mp4")[0]
        apple = db.get_song_identity("/songs/apple.mp4")[0]
        history.record_play(zebra, None, "carol", "Zebra")
        history.record_play(apple, None, "Alice", "apple")
        history.record_play(zebra, None, "Bob", "Zebra")
        # Distinct stored times so date order is unambiguous.
        for offset, play_id in enumerate(
            r[0] for r in db.query("SELECT id FROM plays ORDER BY id")
        ):
            db.execute(
                "UPDATE plays SET played_at = datetime('2026-03-06 10:00:00', ?) WHERE id = ?",
                (f"+{offset} hours", play_id),
            )

    def test_defaults_to_newest_first(self, history, plays):
        assert [p["performer"] for p in history.get_plays()] == ["Bob", "Alice", "carol"]

    def test_by_date_ascending(self, history, plays):
        assert [p["performer"] for p in history.get_plays(sort="played_at", direction="asc")] == [
            "carol",
            "Alice",
            "Bob",
        ]

    def test_by_performer_is_case_insensitive(self, history, plays):
        assert [p["performer"] for p in history.get_plays(sort="performer", direction="asc")] == [
            "Alice",
            "Bob",
            "carol",
        ]

    def test_by_performer_descending(self, history, plays):
        assert [p["performer"] for p in history.get_plays(sort="performer", direction="desc")] == [
            "carol",
            "Bob",
            "Alice",
        ]

    def test_by_song_is_case_insensitive(self, history, plays):
        """apple must precede Zebra; a case-sensitive sort would put Z first."""
        assert [p["song"] for p in history.get_plays(sort="song", direction="asc")] == [
            "apple",
            "Zebra",
            "Zebra",
        ]

    def test_sorting_survives_paging(self, history, plays):
        first = history.get_plays(sort="performer", direction="asc", limit=2, offset=0)
        second = history.get_plays(sort="performer", direction="asc", limit=2, offset=2)
        assert [p["performer"] for p in first + second] == ["Alice", "Bob", "carol"]

    def test_unknown_sort_falls_back_to_date(self, history, plays):
        assert [p["performer"] for p in history.get_plays(sort="nonsense")] == [
            "Bob",
            "Alice",
            "carol",
        ]

    def test_sort_key_cannot_inject_sql(self, history, plays):
        """An unwhitelisted key must never reach the query."""
        injected = "p.played_at; DROP TABLE plays"
        assert len(history.get_plays(sort=injected)) == 3
        assert history.count_plays() == 3


class TestDelete:
    def test_delete_play(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")
        play_id = history.get_plays()[0]["id"]

        assert history.delete_play(play_id) is True
        assert history.get_plays() == []

    def test_delete_unknown_play(self, history):
        assert history.delete_play(999) is False

    def test_delete_session_cascades_to_plays(self, history, song_id):
        session_uuid = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")

        assert history.delete_session(session_uuid) is True
        assert history.get_sessions() == []
        assert history.get_plays() == []

    def test_delete_unknown_session(self, history):
        assert history.delete_session("no-such-uuid") is False

    def test_delete_session_leaves_other_sessions_alone(self, history, song_id):
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")

        history.delete_session(first)

        assert [p["performer"] for p in history.get_plays()] == ["Bob"]


class TestUnnamedSessions:
    """A session the host never named is still a night that happened. The list
    shows it by default -- it is the only place one can be seen at all, and the
    households this feature exists for never press Start."""

    def test_list_shows_auto_started_sessions(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")

        assert len(history.get_sessions()) == 1

    def test_list_hides_them_on_request(self, history, song_id):
        history.record_play(song_id, None, "Alice", "A Song")

        assert history.get_sessions(include_unnamed=False) == []

    def test_named_sessions_are_always_listed(self, history):
        history.start_session("Friday Night")

        assert [s["name"] for s in history.get_sessions()] == ["Friday Night"]

    def test_naming_one_promotes_it_everywhere(self, history, song_id):
        """A night nobody named gets named, and from that moment it is an
        ordinary session on every surface, including the ones that hide the
        unnamed."""
        history.record_play(song_id, None, "Alice", "A Song")
        auto_started = history.get_current_session()["uuid"]

        history.rename_session(auto_started, "Saturday Night")

        assert [s["name"] for s in history.get_sessions(include_unnamed=False)] == [
            "Saturday Night"
        ]

    def test_count_matches_what_the_list_shows(self, history, song_id):
        """A total counting rows the list will not render pages off its own end."""
        history.record_play(song_id, None, "Alice", "A Song")
        history.end_session()
        history.start_session("Friday Night")

        assert history.count_sessions() == 2
        assert history.count_sessions(include_unnamed=False) == 1


class TestClearHistory:
    def test_clearing_a_session_keeps_the_session(self, history, song_id):
        """It may be the night in progress; emptying it must not end it."""
        session_uuid = history.start_session("Tonight")
        history.record_play(song_id, None, "Alice", "A Song")

        assert history.clear_session_plays(session_uuid) is True
        assert history.get_plays() == []
        assert history.get_current_session()["uuid"] == session_uuid

    def test_clearing_a_session_leaves_other_sessions_alone(self, history, song_id):
        first = history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Bob", "A Song")

        history.clear_session_plays(first)

        assert [p["performer"] for p in history.get_plays()] == ["Bob"]

    def test_clearing_an_unknown_session(self, history):
        assert history.clear_session_plays("no-such-uuid") is False

    def test_clearing_a_singer_takes_only_their_plays(self, history, song_id):
        history.start_session("Tonight")
        history.record_play(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "A Song")
        alice = history.singers.find("Alice")["id"]

        history.clear_singer_plays(alice)

        # Bob's play, and the session, both stand.
        assert [p["performer"] for p in history.get_plays()] == ["Bob"]
        assert history.get_current_session()["name"] == "Tonight"

    def test_clearing_a_singer_unblocks_deleting_them(self, history, song_id):
        """The point of the method: a play blocks the row delete until it is gone.
        The two real managers together are what Karaoke.delete_singer orders."""
        history.record_play(song_id, None, "Alice", "A Song")
        alice = history.singers.find("Alice")["id"]

        history.clear_singer_plays(alice)

        assert history.singers.delete_singer("Alice") is True
        assert history.singers.find("Alice") is None

    def test_clearing_a_singer_forgets_their_in_flight_play(self, history, events, song_id):
        """As a reset does: with the open row gone, a transpose restart has
        nothing to reuse, so the song on screen must still record a play."""
        history.record_play(song_id, None, "Alice", "A Song")
        alice = history.singers.find("Alice")["id"]
        history.clear_singer_plays(alice)
        events.emit("song_ended", "transpose")

        history.record_play(song_id, None, "Alice", "A Song")

        assert [p["performer"] for p in history.get_plays()] == ["Alice"]

    def test_reset_removes_every_session_and_play(self, history, song_id):
        history.start_session("One")
        history.record_play(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        history.record_play(song_id, None, "Bob", "Another Song")

        history.clear_all_history()

        assert history.get_sessions() == []
        assert history.get_plays() == []
        assert history.get_current_session() is None

    def test_reset_announces_the_session_going_away(self, history, events, song_id):
        """The splash screen and nav ribbon show the session name and never
        reload, so they only learn it has gone from this event."""
        seen = []
        events.on("session_changed", lambda: seen.append(history.get_current_session_name()))
        history.start_session("Tonight")
        seen.clear()

        history.clear_all_history()

        assert seen == [None]

    def test_the_next_play_starts_a_new_session(self, history, song_id):
        history.start_session("Tonight")
        history.record_play(song_id, None, "Alice", "A Song")
        history.clear_all_history()

        history.record_play(song_id, None, "Bob", "Another Song")

        assert history.get_current_session() is not None
        assert [p["performer"] for p in history.get_plays()] == ["Bob"]

    def test_a_transpose_after_a_reset_still_records_the_play(self, history, events, song_id):
        """A transpose reuses the open play row rather than logging a second one.
        With that row wiped there is nothing to reuse, so the restart has to be
        recorded or the song on screen goes missing from the log entirely."""
        history.record_play(song_id, None, "Alice", "A Song")
        history.clear_all_history()
        events.emit("song_ended", "transpose")

        history.record_play(song_id, None, "Alice", "A Song")

        assert [p["performer"] for p in history.get_plays()] == ["Alice"]


class TestExport:
    def test_exports_session_plays_oldest_first(self, history, sing, song_id):
        session_uuid = history.start_session("One")
        sing(song_id, None, "Alice", "A Song")
        sing(song_id, None, "Bob", "A Song")

        rows = history.export_plays(session_uuid)

        assert [r["performer"] for r in rows] == ["Alice", "Bob"]
        assert rows[0]["song"] == "A Song"

    def test_export_omits_skipped_songs(self, history, events, sing, song_id):
        """The export is a set list of what the room heard, so a song nobody sang
        through does not belong on it."""
        session_uuid = history.start_session("One")
        sing(song_id, None, "Alice", "A Song")
        history.record_play(song_id, None, "Bob", "Abandoned Song")
        events.emit("song_ended", "skip")

        assert [r["performer"] for r in history.export_plays(session_uuid)] == ["Alice"]

    def test_excludes_other_sessions(self, history, sing, song_id):
        session_uuid = history.start_session("One")
        sing(song_id, None, "Alice", "A Song")
        history.start_session("Two")
        sing(song_id, None, "Bob", "A Song")

        assert [r["performer"] for r in history.export_plays(session_uuid)] == ["Alice"]

    def test_unknown_session_exports_nothing(self, history):
        assert history.export_plays("no-such-uuid") == []


class TestSessionChangedEvent:
    """The splash screen never reloads, so it learns the session name from this
    event. Sessions change between songs, when no playback event is coming."""

    @pytest.fixture
    def names(self, history, events):
        """The current session name as of each event, which is what a listener
        re-reading state would put on display."""
        seen = []
        events.on("session_changed", lambda: seen.append(history.get_current_session_name()))
        return seen

    def test_start_session_announces_once(self, history, names):
        history.start_session("Friday")
        # start_session closes any open session first; that must not surface as a
        # separate event, or the splash blanks the name and repaints it.
        assert names == ["Friday"]

    def test_end_then_start_announces_the_new_name(self, history, names):
        history.start_session("Friday")
        history.end_session()
        history.start_session("Saturday")
        assert names == ["Friday", None, "Saturday"]

    def test_rename_announces_the_new_name(self, history, names):
        session_uuid = history.start_session("Friday")
        history.rename_session(session_uuid, "Friday Night")
        assert names[-1] == "Friday Night"

    def test_activate_announces_the_reopened_name(self, history, names):
        friday = history.start_session("Friday")
        history.start_session("Saturday")
        history.activate_session(friday)
        assert names[-1] == "Friday"

    def test_deleting_the_active_session_announces_no_name(self, history, names):
        session_uuid = history.start_session("Friday")
        history.delete_session(session_uuid)
        assert names[-1] is None

    @pytest.mark.parametrize(
        "action",
        [
            lambda h: h.rename_session("no-such-uuid", "x"),
            lambda h: h.activate_session("no-such-uuid"),
            lambda h: h.delete_session("no-such-uuid"),
        ],
    )
    def test_no_announcement_when_nothing_changed(self, history, names, action):
        history.start_session("Friday")
        names.clear()
        assert action(history) is False
        assert names == []


class TestRenameCurrentPerformer:
    def test_moves_a_matching_marker_case_insensitively(self, history):
        history._current_performer = "Dvae"
        history.rename_current_performer("dvae", "Davey")
        assert history._current_performer == "Davey"

    def test_leaves_a_different_name_alone(self, history):
        history._current_performer = "Other"
        history.rename_current_performer("Dvae", "Davey")
        assert history._current_performer == "Other"

    def test_a_transpose_after_a_mid_song_rename_reuses_the_open_row(
        self, history, events, song_id
    ):
        history.record_play(song_id, None, "Dvae", "A")
        # A transpose ends the stream but holds the play row open.
        events.emit("song_ended", "transpose")
        history.rename_current_performer("Dvae", "Davey")
        # The restart under the new name must reuse the row, not log a second play.
        history.record_play(song_id, None, "Davey", "A")
        events.emit("song_ended", "complete")
        assert len(history.get_plays()) == 1
