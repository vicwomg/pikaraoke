"""Play history: session tracking, play recording, and reporting queries."""

import uuid

from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.singer_manager import SingerManager

# A session name is shown across a TV on the splash screen at 2rem with wide
# letter spacing, where roughly this much still fits on one line at 720p. Longer
# names are not wrong, only unreadable, so this caps what can be stored rather
# than trying to shrink what is displayed.
SESSION_NAME_MAX_LENGTH = 60

# How long a gap between plays ends an auto-started session. Long enough that a
# real break -- a meal, a film, everyone going outside -- does not split one
# evening into two sessions; short enough that tonight is never yesterday's.
STALE_SESSION_HOURS = 6

# What a reset is allowed to destroy: every play on record, or one session's.
RESET_SCOPES = ["all", "session"]


# Which song a play was of, as one groupable value.
#
# Deliberately built only from columns frozen on the play row. song_id is not
# among them: it goes NULL when a song is deleted but a re-added copy of the
# same song gets a fresh id, so plays either side of a library rebuild would key
# differently and split into two rankings. youtube_id and song_title are written
# once and never move, so every play of one song keys the same way for good.
#
# Namespaced so an id can never collide with a title that reads like one.
# Concatenating a NULL yields NULL in SQLite, which is what makes COALESCE fall
# through to the title for local rips, which have no YouTube id.
_SONG_KEY = "COALESCE('y:' || p.youtube_id, 't:' || LOWER(p.song_title))"

# Sortable columns for the play log, keyed by what the UI sends. These
# interpolate into SQL, so the sort key is looked up here and never used raw.
_PLAY_SORTS = {
    "played_at": "p.played_at",
    "performer": "si.name COLLATE NOCASE",
    "song": "p.song_title COLLATE NOCASE",
}


def _local(column: str, alias: str) -> str:
    """Render a UTC timestamp column as local time.

    Timestamps are stored UTC so that ordering survives a daylight-saving
    rollback, but the host only ever wants wall-clock time. Converting here in SQL
    keeps it to one place, rather than one conversion in Python for the
    server-rendered pages and another in JavaScript for the fetched ones.
    """
    return f"datetime({column}, 'localtime') AS {alias}"


# A performance: a song somebody sang through. A skipped song stays on record,
# but it is not something that happened at the party, so no screen counts it.
_SUNG = "p.completed = 1"

# The same, plus the song being sung right now, whose `completed` is not settled
# until it ends. Only the play log wants that unresolved row: it is exactly what
# renders as "Playing".
_SUNG_OR_PLAYING = "(p.completed = 1 OR p.ended_at IS NULL)"


def _plays_filter(
    session_uuid: str | None,
    condition: str | None,
    performer: str | None = None,
    song: str | None = None,
    youtube_id: str | None = None,
    room: str | None = None,
) -> tuple[str, tuple]:
    """Build the WHERE clause narrowing a query over `plays p`, and its parameters.

    Args:
        session_uuid: Scope to one session. Matched on uuid rather than joined,
            so callers only need the id the UI already carries.
        condition: _SUNG or _SUNG_OR_PLAYING, or None to take every play on
            record.
        room: Scope to the plays of one room's sessions, for the activity reports
            a room shows of its own nights. None leaves a report venue-wide.
        performer: Scope to one singer, resolved to their singer row so the
            match is on identity rather than on the string the play was written
            under -- one name is one person wherever it is counted, which is what
            keeps a scoped log in step with the ranking that opened it.
        song: Scope to one song, by the title it was played under.
        youtube_id: The same song's id, when it has one. Given both, the id
            decides and the title is only a label -- see below.
    """
    clauses = []
    params: tuple = ()
    if session_uuid:
        clauses.append("p.session_id = (SELECT id FROM sessions WHERE uuid = ?)")
        params += (session_uuid,)
    if room is not None:
        clauses.append("p.session_id IN (SELECT id FROM sessions WHERE room = ?)")
        params += (room,)
    if performer:
        clauses.append("p.singer_id = (SELECT id FROM singers WHERE name = ? COLLATE NOCASE)")
        params += (performer,)
    # Selects exactly the plays _SONG_KEY groups together, so a log opened from a
    # chart row holds the plays that row counted. A library often holds several
    # downloads of one popular song: they rank separately, so matching on title
    # alone would open one list for two rows and disagree with both.
    if youtube_id:
        clauses.append("p.youtube_id = ?")
        params += (youtube_id,)
    elif song:
        # A local rip has no id, and keys on its title instead.
        clauses.append("p.youtube_id IS NULL AND p.song_title = ? COLLATE NOCASE")
        params += (song,)
    if condition:
        clauses.append(condition)
    return ("WHERE " + " AND ".join(clauses) if clauses else ""), params


class PlayHistoryManager:
    """Records who sang what and when, grouped into sessions.

    Sessions are time brackets the host names and ends from the Sessions page.
    A play cannot exist without one -- plays.session_id is NOT NULL -- so
    record_play() opens an unnamed session when none is running, which is what
    lets the play log and rankings work for a household that never starts one by
    hand. That session is deliberately invisible: unnamed, so it stays off the
    splash screen and the nav ribbon.

    It is also closed again, by _roll_over_stale_session(), once the singing has
    stopped for long enough. Opening one without ever closing it would give the
    households this exists for a single session spanning the life of the install,
    so the play log, rankings and export could no longer tell one night from
    another -- which is the whole of what they are for.
    """

    def __init__(
        self,
        db: KaraokeDatabase,
        events: EventSystem,
        singers: SingerManager,
        room: str = "default",
    ) -> None:
        self.db = db
        self.events = events
        self.singers = singers
        # This server's room: stamped on the sessions it opens and the filter on
        # every session read, so servers sharing one database keep to their own.
        self.room = room
        # The play still in flight, or None when nothing is playing. Only the
        # in-process bookkeeping for resolving it; readers get the state from
        # plays.ended_at instead. The song and performer alongside it identify
        # that performance, so a transpose can recognise its own restart.
        self._current_play_id: int | None = None
        self._current_song_id: int | None = None
        self._current_performer: str | None = None
        self._resuming = False
        self._close_orphaned_plays()
        # Give any play recorded before singers existed its singer_id, so the
        # joins below never drop a row. Idempotent, so it runs on every start-up.
        self.singers.backfill()
        # The open session, cached because the nav ribbon reads it on every page
        # render and the now_playing broadcast on every queue or playback change,
        # while only the mutations below can change it. Loaded lazily;
        # _session_cached separates "no session" from "not looked up yet".
        self._cached_session: dict | None = None
        self._session_cached = False
        self.events.on("song_ended", self._on_song_ended)
        self.events.on("song_renamed", self._on_song_renamed)

    def _on_song_renamed(self, song_id: int, title: str) -> None:
        """Carry a renamed song's plays over to its new title.

        Reporting identifies a song with no YouTube id by its title, so leaving
        old plays under the old one would rank a renamed local rip twice. Scoped
        to song_id, which is exactly the set of plays the library still links to
        this file; plays of a song that has since been deleted keep the title
        they were recorded under, there being nothing better to give them.
        """
        self.db.execute("UPDATE plays SET song_title = ? WHERE song_id = ?", (title, song_id))

    def _close_orphaned_plays(self) -> None:
        """Resolve plays left open by a previous process.

        An unresolved play means "singing right now", which can only be true of
        the process that wrote it. Anything still open at startup was cut short
        by a crash or a restart, so it is closed here rather than reading as a
        song that has been playing since last week. ended_at is backdated to
        played_at: the real end time went down with the old process, and
        stamping it now would invent a performance spanning the downtime.

        Scoped to this room, so one server's restart leaves another room's
        in-flight play alone.
        """
        self.db.execute(
            "UPDATE plays SET ended_at = played_at WHERE ended_at IS NULL "
            "AND session_id IN (SELECT id FROM sessions WHERE room = ?)",
            (self.room,),
        )

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def _announce_session_change(self) -> None:
        """Drop the cached session and tell listeners it moved.

        Every mutation below ends here, so the cache cannot outlive a write.
        """
        self._session_cached = False
        self.events.emit("session_changed")

    def _close_open_session(self) -> None:
        """Close the active session without announcing it.

        The public mutations below announce once when they have finished, so the
        ones that close a session on their way to opening another use this and
        emit a single event rather than one per statement.
        """
        if self.get_current_session() is None:
            return
        self.db.execute(
            "UPDATE sessions SET ended_at = CURRENT_TIMESTAMP "
            "WHERE ended_at IS NULL AND room = ?",
            (self.room,),
        )

    def _roll_over_stale_session(self) -> None:
        """Close an abandoned auto-started session so the next play starts a night.

        Nothing else ever closes a session on its own -- start_session(),
        end_session() and activate_session() are all explicit host actions -- so
        without this the invisible session record_play() opens stays open for
        good, and every play for the rest of the install's life lands in it.

        Only unnamed sessions. A named one belongs to the host, who may be
        resuming it after a long break, and ending it behind their back would be
        worse than the bug this fixes. The duration a named session has run is
        deliberately not consulted: a night is bounded by when the singing
        stopped, not by when it began.
        """
        session = self.get_current_session()
        if session is None or session["name"] is not None:
            return

        # One statement, so the staleness test cannot disagree with what gets
        # written. ended_at is back-dated to the last play for the same reason
        # _close_orphaned_plays() back-dates: the night ended when the singing
        # did, and stamping now would invent a session spanning the silence. A
        # session that never saw a play falls back to when it started, which is
        # also the only timestamp it has.
        last_activity = """
            COALESCE(
                (SELECT MAX(played_at) FROM plays WHERE session_id = sessions.id),
                started_at
            )
        """
        closed = self.db.execute(
            f"""
            UPDATE sessions SET ended_at = {last_activity}
            WHERE id = ? AND {last_activity} < datetime('now', ?)
            """,
            (session["id"], f"-{STALE_SESSION_HOURS} hours"),
        )
        if closed.rowcount:
            # Silently, like _close_open_session(): record_play() opens the
            # replacement immediately and start_session() announces that, so
            # listeners see one move rather than a close and an open.
            self._session_cached = False

    def start_session(self, name: str | None = None) -> str:
        """Start a session and return its UUID.

        Closes any session still open, so "current" is never ambiguous.

        Args:
            name: What the splash screen shows while the session runs. The host
                names a session as they start it, so the only unnamed sessions
                are the ones record_play() auto-starts with nobody there to name
                them -- which is why a blank name is stored as none at all rather
                than as an empty label.
        """
        if name is not None:
            name = name.strip() or None
        self._close_open_session()
        session_uuid = str(uuid.uuid4())
        self.db.execute(
            "INSERT INTO sessions (uuid, name, room) VALUES (?, ?, ?)",
            (session_uuid, name, self.room),
        )
        self._announce_session_change()
        return session_uuid

    def end_session(self) -> None:
        """Close the active session, if there is one."""
        self._close_open_session()
        self._announce_session_change()

    def get_current_session(self) -> dict | None:
        """Return the open session, or None if none is active."""
        if not self._session_cached:
            rows = self.db.query(
                f"""
                SELECT id, uuid, name, {_local("started_at", "started_at")}, ended_at
                FROM sessions WHERE room = ? AND ended_at IS NULL ORDER BY id DESC LIMIT 1
                """,
                (self.room,),
            )
            self._cached_session = dict(rows[0]) if rows else None
            self._session_cached = True
        return self._cached_session

    def get_current_session_name(self) -> str | None:
        """Return the open session's name, or None when it is unnamed or absent.

        Sessions auto-start unnamed on the first play, so callers that surface
        the name to a user (the nav ribbon, the splash screen) want those
        treated the same as no session at all rather than rendering "None".
        """
        session = self.get_current_session()
        return session["name"] if session else None

    def has_active_session(self) -> bool:
        """Whether a session is open, regardless of whether it has been named.

        Distinct from get_current_session_name(), which returns None for an
        auto-started session too. KJ mode gates on this, so conflating the two
        would lock the host out of a session that is running but not yet named.
        """
        return self.get_current_session() is not None

    def get_sessions(
        self, limit: int = 50, offset: int = 0, include_unnamed: bool = True
    ) -> list[dict]:
        """Return a page of sessions, newest first, each with its play count.

        The count is a correlated subquery rather than a join-and-group so the
        LIMIT bounds the work: grouping first would aggregate every play ever
        recorded just to render ten rows.

        Args:
            include_unnamed: Include the sessions record_play() auto-starts.
                On by default: this list is the only place they can be seen at
                all, and a household that never names a night would otherwise
                find it empty. The list styles them apart instead of hiding
                them, and the Sessions page offers a checkbox to filter them out.
        """
        where = "WHERE s.room = ?"
        if not include_unnamed:
            where += " AND s.name IS NOT NULL"
        rows = self.db.query(
            f"""
            SELECT s.id, s.uuid, s.name,
                   {_local("s.started_at", "started_at")},
                   {_local("s.ended_at", "ended_at")},
                   (SELECT COUNT(*) FROM plays p
                    WHERE p.session_id = s.id AND {_SUNG}) AS play_count
            FROM sessions s
            {where}
            ORDER BY s.started_at DESC, s.id DESC
            LIMIT ? OFFSET ?
            """,
            (self.room, limit, offset),
        )
        return [dict(row) for row in rows]

    def session_exists(self, session_uuid: str) -> bool:
        """Whether a session with this UUID is on record in this room.

        Callers that return nothing for an unknown session need this to tell it
        apart from a session that simply has no plays. Room-scoped, so it is also
        what confines activate_session and clear_session_plays to this room: a
        UUID from another room reads as absent.
        """
        return bool(
            self.db.query(
                "SELECT id FROM sessions WHERE uuid = ? AND room = ?",
                (session_uuid, self.room),
            )
        )

    def activate_session(self, session_uuid: str) -> bool:
        """Reopen a session so new plays land in it, closing any other open one.

        Ending a session is otherwise one-way, so a mis-clicked End would split
        a night across two sessions with no way to rejoin them.
        """
        # Before _close_open_session: a cross-room UUID bails without first
        # closing this room's open night.
        if not self.session_exists(session_uuid):
            return False
        self._close_open_session()
        self.db.execute(
            "UPDATE sessions SET ended_at = NULL WHERE uuid = ? AND room = ?",
            (session_uuid, self.room),
        )
        self._announce_session_change()
        return True

    def count_sessions(self, include_unnamed: bool = True) -> int:
        """Return the total number of sessions, so a paged list can say so.

        Takes the same filter as get_sessions(), or the pager runs off the end
        of the list it is paging.
        """
        where = "WHERE room = ?"
        if not include_unnamed:
            where += " AND name IS NOT NULL"
        return self.db.query(f"SELECT COUNT(*) FROM sessions {where}", (self.room,))[0][0]

    def rename_session(self, session_uuid: str, name: str) -> bool:
        """Name a session (typically one that auto-started unnamed).

        Blank names are stored as none at all, matching start_session: a
        whitespace-only name is truthy everywhere it is read, so it would render
        as an empty session ribbon rather than as no session name.
        """
        cursor = self.db.execute(
            "UPDATE sessions SET name = ? WHERE uuid = ? AND room = ?",
            (name.strip() or None, session_uuid, self.room),
        )
        if cursor.rowcount == 0:
            return False
        # Renaming an old session cannot change what is on display, but telling
        # the difference costs a query to find the active one; the listeners
        # only re-read state they already hold.
        self._announce_session_change()
        return True

    def delete_session(self, session_uuid: str) -> bool:
        """Delete a session and, by cascade, all of its plays."""
        cursor = self.db.execute(
            "DELETE FROM sessions WHERE uuid = ? AND room = ?", (session_uuid, self.room)
        )
        if cursor.rowcount == 0:
            return False
        # Deleting the active session leaves none active, so the name on display
        # has to come down.
        self._announce_session_change()
        return True

    # ------------------------------------------------------------------
    # Play recording
    # ------------------------------------------------------------------

    def record_play(
        self, song_id: int | None, youtube_id: str | None, performer: str, song_title: str
    ) -> None:
        """Record a play against the active session, auto-starting one if needed.

        An auto-started session left idle since yesterday is closed first, so
        the play below opens a fresh one through the same path rather than
        joining a night that ended hours ago.

        Args:
            song_id: The live library row, for joining to current metadata. Goes
                NULL when the song is deleted.
            youtube_id: The song's durable identity, which reporting groups on.
                None for local rips, which fall back to the title.
            song_title: The title as displayed when it was sung, stored rather
                than looked up later so the log survives the song being deleted
                from the library. A side effect is that toggling title tidying
                afterwards does not rewrite history, which is the point.
        """
        if self._resuming:
            self._resuming = False
            if self._current_song_id == song_id and self._current_performer == performer:
                # Same performance restarting in a new key. Reusing the open row
                # keeps it to one play, so a transpose cannot inflate rankings.
                return

        self._roll_over_stale_session()
        session = self.get_current_session()
        if session is None:
            self.start_session()
            session = self.get_current_session()

        # Resolve the name to its singer row and store both: the id is what every
        # report now groups and joins on, and performer stays on the row as the
        # casing sung under, still NOT NULL on every shipped database.
        singer_id = self.singers.get_or_create(performer)
        cursor = self.db.execute(
            "INSERT INTO plays (session_id, song_id, youtube_id, song_title, performer, singer_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (session["id"], song_id, youtube_id, song_title, performer, singer_id),
        )
        self._current_play_id = cursor.lastrowid
        self._current_song_id = song_id
        self._current_performer = performer
        # After the write, never before: listeners re-read the log, and one told
        # early would read the row it was told about in its old state.
        self.events.emit("play_logged")

    def _on_song_ended(self, reason: str | None = None, sung: bool = False) -> None:
        """Close the pending play, recording whether it was sung through.

        A natural end (reason "complete") counts as sung, and so does an early
        end the controller reports as past the sung threshold. An early end short
        of it does not. Stamping ended_at takes the row out of the "playing right
        now" state.
        """
        # A transpose or re-cue restart ends the stream but not the performance:
        # hold the row open so the restart reuses it instead of logging a second.
        if reason in ("transpose", "restart") and self._current_play_id is not None:
            self._resuming = True
            return

        self._resuming = False
        if self._current_play_id is None:
            return
        self.db.execute(
            "UPDATE plays SET ended_at = CURRENT_TIMESTAMP, completed = ? WHERE id = ?",
            (1 if reason == "complete" or sung else 0, self._current_play_id),
        )
        self._current_play_id = None
        self._current_song_id = None
        self._current_performer = None
        self.events.emit("play_logged")

    def rename_current_performer(self, old_name: str, new_name: str) -> None:
        """Point the in-flight play's performer marker at a renamed singer.

        record_play() recognises a transpose restart by _current_performer ==
        performer, so a singer who renames mid-song and then changes key would
        otherwise log a second play. The play row reads its name through
        singer_id (the row the rename moved), so only this marker needs touching.
        """
        if self._current_performer and self._current_performer.lower() == old_name.lower():
            self._current_performer = new_name

    def _forget_deleted_play(self) -> None:
        """Drop the in-flight bookkeeping when a reset has taken its row away.

        A transpose restart reuses the open row on the strength of this state
        alone, so leaving it set would record no play at all for the song still
        on screen.
        """
        if self._current_play_id is None:
            return
        if self.db.query("SELECT 1 FROM plays WHERE id = ?", (self._current_play_id,)):
            return
        self._current_play_id = None
        self._current_song_id = None
        self._current_performer = None

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_plays(
        self,
        session_uuid: str | None = None,
        limit: int = 100,
        offset: int = 0,
        sort: str = "played_at",
        direction: str = "desc",
        include_skipped: bool = True,
        performer: str | None = None,
        song: str | None = None,
        youtube_id: str | None = None,
    ) -> list[dict]:
        """Return a page of the play log, optionally scoped to one session.

        Sorting happens here rather than in the page because the log is paged:
        sorting a single page would only order the rows already fetched.

        Each row carries file_path, the song's place in the library today, so
        the log can offer it back to the queue. NULL once the song has been
        deleted, which is what the page reads to withhold the offer.

        Args:
            sort: One of _PLAY_SORTS. Anything else falls back to played_at.
            direction: "asc", or descending for anything else.
            include_skipped: Show the songs nobody sang through. On by default:
                this is the only surface that shows them at all, and a play cut
                short by a crash is marked the same way as one the singer
                abandoned.
            performer: Scope to one singer, case-insensitively.
            song: Scope to one song, by the title it was played under.
            youtube_id: The same song's id, when it has one, which decides the
                match. Also returned on every row, so the log can link a song to
                the rest of its own plays.
        """
        order = _PLAY_SORTS.get(sort, _PLAY_SORTS["played_at"])
        ascending = "ASC" if direction == "asc" else "DESC"
        where, params = _plays_filter(
            session_uuid,
            None if include_skipped else _SUNG_OR_PLAYING,
            performer,
            song,
            youtube_id,
            room=self.room,
        )

        rows = self.db.query(
            f"""
            SELECT p.id, {_local("p.played_at", "played_at")}, si.name AS performer, p.completed,
                   -- NULL only while it is actually playing, which is how the
                   -- log tells "singing now" from "was skipped".
                   p.ended_at IS NOT NULL AS has_ended,
                   p.song_title AS song,
                   p.youtube_id,
                   s.file_path
            FROM plays p
            JOIN singers si ON si.id = p.singer_id
            LEFT JOIN songs s ON s.id = p.song_id
            {where}
            ORDER BY {order} {ascending}, p.id {ascending}
            LIMIT ? OFFSET ?
            """,
            params + (limit, offset),
        )
        return [dict(row) for row in rows]

    def count_plays(
        self,
        session_uuid: str | None = None,
        include_skipped: bool = True,
        performer: str | None = None,
        song: str | None = None,
        youtube_id: str | None = None,
    ) -> int:
        """Return the total number of plays, optionally scoped to one session.

        Takes the same filter as get_plays(), or the pager offers a page the log
        cannot fill.
        """
        where, params = _plays_filter(
            session_uuid,
            None if include_skipped else _SUNG_OR_PLAYING,
            performer,
            song,
            youtube_id,
            room=self.room,
        )
        return self.db.query(f"SELECT COUNT(*) FROM plays p {where}", params)[0][0]

    def get_singers(
        self,
        session_uuid: str | None = None,
        limit: int | None = None,
        completed_only: bool = False,
    ) -> list[dict]:
        """Return performers with play counts, most active first.

        Scoped to one session when given; otherwise every performer on record.
        The name comes from the singer row, so a performer renders the same way
        wherever they appear.

        Args:
            limit: Cap on rows returned. Callers showing a leaderboard or an
                autocomplete want a handful, and the full list grows without
                bound over a venue's lifetime.
            completed_only: Count only songs sung through, for the rankings and
                the per-session singer panel. Off for the queue's name
                autocomplete, which is a directory of who sings here rather than
                a report of what was sung.
        """
        # Room-scoped as a rankings report; venue-wide as the name directory.
        where, params = _plays_filter(
            session_uuid,
            _SUNG if completed_only else None,
            room=self.room if completed_only else None,
        )

        limit_clause = ""
        if limit is not None:
            # Only needed to decide which rows the LIMIT keeps; the outer query
            # establishes the returned order either way.
            limit_clause = "ORDER BY play_count DESC, last_played DESC LIMIT ?"
            params += (limit,)

        # Counting and naming are separated so the LIMIT lands between them: the
        # grouped query touches only plays, and the singers join runs on the few
        # rows the LIMIT kept rather than once per performer on record. Both
        # ORDER BYs key off the raw UTC column rather than the converted alias,
        # so ranking survives a daylight-saving rollback.
        rows = self.db.query(
            f"""
            WITH totals AS (
                SELECT p.singer_id, COUNT(*) AS play_count, MAX(p.played_at) AS last_played
                FROM plays p
                {where}
                GROUP BY p.singer_id
                {limit_clause}
            )
            SELECT si.name AS performer,
                   t.play_count,
                   {_local("t.last_played", "last_played")}
            FROM totals t
            JOIN singers si ON si.id = t.singer_id
            ORDER BY t.play_count DESC, t.last_played DESC
            """,
            params,
        )
        return [dict(row) for row in rows]

    def get_turns_taken(self) -> dict[str, int]:
        """Return how many songs each singer has sung through tonight, keyed lower-case.

        What the fair queue shares turns out against, so it is scoped to the
        active session and counts neither skipped songs nor the one on screen,
        whose row does not settle until it ends.
        """
        session = self.get_current_session()
        if session is None:
            return {}
        rows = self.db.query(
            f"SELECT si.name AS performer, COUNT(*) AS turns FROM plays p "
            f"JOIN singers si ON si.id = p.singer_id "
            f"WHERE p.session_id = ? AND {_SUNG} GROUP BY p.singer_id",
            (session["id"],),
        )
        # Folding again in Python can merge two of SQLite's ASCII-only groups.
        turns: dict[str, int] = {}
        for row in rows:
            turns[row["performer"].lower()] = turns.get(row["performer"].lower(), 0) + row["turns"]
        return turns

    def get_top_songs(self, limit: int = 20, session_uuid: str | None = None) -> list[dict]:
        """Return the most-played songs, counting each one across its renames.

        Grouped on _SONG_KEY rather than joined to the library, so a song keeps
        its history through a rename and past its own deletion. Labelled with
        the most recent title it was played under, so a renamed song reads by
        its current name rather than whichever spelling happened to be first.

        Each row carries file_path, the song's place in the library today, so
        the chart can offer it back to the queue. NULL once the song has been
        deleted, which is what the page reads to withhold the offer.

        Scoped to one session when given; otherwise every play on record. Only
        songs sung through are counted: a skip says the room did not want the
        song, which is the opposite of what a most-played chart claims.
        """
        where, params = _plays_filter(session_uuid, _SUNG, room=self.room)
        # MAX(p.id) in the inner query is what picks which row the bare
        # song_title comes from: SQLite resolves bare columns in an aggregate
        # query against the row that produced the max, so the label is the
        # latest title rather than an arbitrary one. Keyed on id rather than
        # played_at because it is unique -- two plays within the same second
        # would make the max, and so the label, ambiguous.
        #
        # The library lookup hangs off that same latest play and sits outside
        # the grouping, so the LIMIT bounds it: joining before the group would
        # touch the library once per play ever recorded to rank twenty rows.
        rows = self.db.query(
            f"""
            SELECT top.song, top.youtube_id, top.play_count, s.file_path
            FROM (
                -- youtube_id is part of the group key, so every play in a group
                -- carries the same one and a bare column is unambiguous. Returned
                -- so the chart can link a row to exactly the plays it counted.
                SELECT p.song_title AS song, p.youtube_id, COUNT(*) AS play_count,
                       MAX(p.id) AS last_play_id
                FROM plays p
                {where}
                GROUP BY {_SONG_KEY}
                ORDER BY play_count DESC, song
                LIMIT ?
            ) top
            JOIN plays last ON last.id = top.last_play_id
            LEFT JOIN songs s ON s.id = last.song_id
            ORDER BY top.play_count DESC, top.song
            """,
            params + (limit,),
        )
        return [dict(row) for row in rows]

    def delete_play(self, play_id: int) -> bool:
        """Delete a single play from the log."""
        cursor = self.db.execute("DELETE FROM plays WHERE id = ?", (play_id,))
        return cursor.rowcount > 0

    def clear_session_plays(self, session_uuid: str) -> bool:
        """Delete every play in a session, leaving the session itself standing.

        The session may be the one running, and ending it from a reporting page
        would be a surprise nobody asked for.
        """
        if not self.session_exists(session_uuid):
            return False
        self.db.execute(
            "DELETE FROM plays WHERE session_id = (SELECT id FROM sessions WHERE uuid = ?)",
            (session_uuid,),
        )
        self._forget_deleted_play()
        return True

    def clear_singer_plays(self, singer_id: int) -> None:
        """Delete every play by one singer, leaving the sessions standing.

        The counterpart to clear_session_plays on the other axis, and for the
        same reasons: a singer's history is erased so the admin can then remove
        their row, which the plays' foreign key otherwise forbids. A session
        left empty of its only singer stays, as clearing a session's plays
        leaves the session. Forgets the in-flight play when it was theirs, so a
        transpose restart does not try to reuse a row that is now gone.
        """
        self.db.execute("DELETE FROM plays WHERE singer_id = ?", (singer_id,))
        self._forget_deleted_play()

    def clear_all_history(self) -> None:
        """Delete every session and every play.

        Sessions go with the plays: a list of nights that no longer contain
        anything is noise. The open one goes too, so the next song auto-starts a
        genuinely new night.
        """
        # Plays cascade from sessions, and a play cannot exist without one.
        self.db.execute("DELETE FROM sessions")
        self._forget_deleted_play()
        self._announce_session_change()

    def export_plays(self, session_uuid: str) -> list[dict]:
        """Return a session's performances oldest first, for export.

        Songs sung through only, matching every other surface: the export is a
        set list of what the room heard, not an audit of the playback engine.
        """
        where, params = _plays_filter(session_uuid, _SUNG)
        rows = self.db.query(
            f"""
            SELECT {_local("p.played_at", "played_at")}, si.name AS performer,
                   p.song_title AS song
            FROM plays p
            JOIN singers si ON si.id = p.singer_id
            {where}
            ORDER BY p.played_at, p.id
            """,
            params,
        )
        return [dict(row) for row in rows]
