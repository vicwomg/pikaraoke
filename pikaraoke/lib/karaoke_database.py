"""SQLite database layer for persistent song library storage."""

import os
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from pikaraoke.lib.get_platform import get_data_directory

# Bump when the schema changes and add a branch to _migrate().
_SCHEMA_VERSION = 7

# A library file uses its row ID. A downloadable track keeps its video ID
# independently of the file, so eviction never destroys a playlist entry.
_PLAYLIST_ENTRIES = """
CREATE TABLE IF NOT EXISTS playlist_songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    song_id INTEGER REFERENCES songs(id) ON DELETE CASCADE,
    youtube_id TEXT,
    label TEXT,
    position INTEGER NOT NULL CHECK(position >= 0),
    added_at TEXT DEFAULT CURRENT_TIMESTAMP,
    CHECK ((song_id IS NULL) != (youtube_id IS NULL)),
    UNIQUE(playlist_id, song_id),
    UNIQUE(playlist_id, youtube_id),
    UNIQUE(playlist_id, position)
);
"""

_SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT UNIQUE NOT NULL,
    youtube_id TEXT,
    format TEXT NOT NULL,
    -- Exact seconds from the container header; NULL until a file is probed.
    -- The CDG -t trim reuses this, so it is stored unrounded: SQLite keeps the
    -- fractional value as REAL despite the INTEGER affinity. Surfaces round it.
    duration INTEGER,
    artist TEXT,
    title TEXT,
    variant TEXT,
    year INTEGER,
    genre TEXT,
    -- Detected from the audio in a future update: "A", "F#m".
    musical_key TEXT,
    -- Which track of a multi-track file is the backing track; NULL for the
    -- file's default.
    audio_track INTEGER,
    -- "left" or "right" when the other side carries the vocals; NULL for stereo.
    audio_channel TEXT,
    -- Measured once, so playback can be levelled without analysing it live.
    loudness_lufs REAL,
    metadata_status TEXT DEFAULT 'pending',
    enrichment_attempts INTEGER DEFAULT 0,
    last_enrichment_attempt TEXT,
    -- Disposable: cleared whenever suggestions are re-run, unlike the durable
    -- year/genre above. suggested_score is the API's 0-100 match confidence.
    suggested_genre TEXT,
    suggested_year INTEGER,
    suggested_score INTEGER,
    -- Storefront the suggestions came from, so a country change re-enriches
    -- only the rows matched against a different one.
    metadata_country TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_youtube_id ON songs(youtube_id);
CREATE INDEX IF NOT EXISTS idx_artist ON songs(artist);
CREATE INDEX IF NOT EXISTS idx_title ON songs(title);
CREATE INDEX IF NOT EXISTS idx_metadata_status ON songs(metadata_status);

CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT
);

-- Timestamps are stored UTC (CURRENT_TIMESTAMP) and converted to local time on
-- read. Storing UTC keeps ordering correct across a daylight-saving rollback,
-- which local wall-clock times would not.
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT UNIQUE NOT NULL,
    name TEXT,
    started_at TEXT DEFAULT CURRENT_TIMESTAMP,
    ended_at TEXT,
    -- Scopes a session to one room, so servers sharing this database do not
    -- close each other's open night. 'default' for a single server. NOCASE so
    -- "Lounge" and "lounge" are one room, as for a singer's name.
    room TEXT NOT NULL DEFAULT 'default' COLLATE NOCASE
);

CREATE INDEX IF NOT EXISTS idx_sessions_room_open ON sessions(room, ended_at);

-- NOCASE so "Mike" and "mike" are one singer.
CREATE TABLE IF NOT EXISTS singers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    -- Optional name-lock hash, NULL until a singer protects their name; unused yet.
    secret_hash TEXT,
    -- A tombstone: the surviving singer's id once an admin merges this name
    -- away, NULL on a live singer. Kept rather than deleted so a device still on
    -- the old name is told to re-name rather than silently re-forking a row.
    -- ON DELETE CASCADE: deleting the survivor sweeps its redirect tombstones,
    -- which point nowhere once it is gone (a device on the old name re-forks).
    merged_into INTEGER REFERENCES singers(id) ON DELETE CASCADE,
    -- Relative path to an uploaded avatar; NULL until set. Reserved here, written
    -- only once avatars land behind the name lock (never on an unprotected name).
    avatar_path TEXT
);

-- Three ways of saying "which song", each for a different job:
--   song_id     the live link, for joining to current metadata. Goes NULL when
--               the song is deleted, and a re-added copy gets a fresh id, so
--               this is only ever a join -- never an identity.
--   youtube_id  the durable identity, a property of the video rather than of
--               the row or the file, so it survives rename, move, delete and
--               re-download. NULL for local rips, which have no such id.
--   song_title  the identity of last resort, and what the log displays. Kept
--               current through renames (PlayHistoryManager subscribes to
--               song_renamed) so a local rip stays one song in the rankings,
--               but never rewritten by a title-tidy toggle, which is a display
--               preference rather than a correction.
-- Reporting keys on COALESCE(youtube_id, song_title) -- see _SONG_KEY.
--
-- ended_at is NULL only while the song is actually playing, so the three states
-- (playing / played through / ended early) live in the row rather than in a
-- manager's memory, and survive a restart.
CREATE TABLE IF NOT EXISTS plays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    song_id INTEGER,
    youtube_id TEXT,
    song_title TEXT NOT NULL,
    performer TEXT NOT NULL,
    -- Written for every play (record_play resolves the singer, backfill fills
    -- rows from before singers existed); every report joins singers on it.
    singer_id INTEGER,
    -- The shift the singer settled on, not the key the song is in: that is
    -- songs.musical_key. Written when the play ends, because it can change
    -- while the song runs.
    semitones INTEGER DEFAULT 0,
    played_at TEXT DEFAULT CURRENT_TIMESTAMP,
    ended_at TEXT,
    completed INTEGER DEFAULT 0,
    FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE SET NULL,
    -- No ON DELETE: a singer with plays cannot be deleted.
    FOREIGN KEY (singer_id) REFERENCES singers(id)
);

-- Composite rather than session_id alone: the play log filters by session and
-- orders by played_at, and one index serving both avoids a sort per page. The
-- leftmost prefix still covers the session_id lookups on its own.
CREATE INDEX IF NOT EXISTS idx_plays_session_played_at ON plays(session_id, played_at);
CREATE INDEX IF NOT EXISTS idx_plays_played_at ON plays(played_at);
-- Performer queries now join singers on singer_id, so nothing reads through a
-- performer index any more. Dropped here rather than merely uncreated, so an
-- upgraded database stops paying to maintain it on every play.
DROP INDEX IF EXISTS idx_plays_performer;
-- Foreign keys are enforced, so SQLite scans for referencing plays on every
-- song delete. Without this, a library sync that drops songs scans the whole
-- plays table once per deleted row.
CREATE INDEX IF NOT EXISTS idx_plays_song ON plays(song_id);
-- Likewise for a singer delete.
CREATE INDEX IF NOT EXISTS idx_plays_singer ON plays(singer_id);

-- One row per (singer, song): what this singer has saved about it. The same
-- three ways of naming a song as plays, for the same reasons -- song_id the
-- live link, youtube_id the durable identity, song_title the label of last
-- resort, kept current through renames (SingerManager subscribes to
-- song_renamed). Either a star or a saved key creates the row.
CREATE TABLE IF NOT EXISTS singer_songs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    singer_id INTEGER NOT NULL,
    song_id INTEGER,
    youtube_id TEXT,
    song_title TEXT NOT NULL,
    -- Starred: the singer marked this a favourite. One preference, not the
    -- row's only reason to exist.
    starred INTEGER NOT NULL DEFAULT 0,
    -- Saved key: the shift this singer wants this song in. NULL = none saved.
    -- Present but unwritten until a pitch UI exists, as plays.singer_id shipped.
    semitones INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (singer_id) REFERENCES singers(id) ON DELETE CASCADE,
    FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE SET NULL
);
-- Identity, not row: a second star on the same song is an upsert, keyed the
-- way _SONG_KEY groups plays so a youtube song is one favourite across its
-- redownloads and a local rip one across renames.
CREATE UNIQUE INDEX IF NOT EXISTS idx_singer_songs_identity
    ON singer_songs(singer_id, COALESCE('y:' || youtube_id, 't:' || LOWER(song_title)));
-- As idx_plays_song: foreign keys are enforced, so a library sync that drops a
-- song would otherwise scan this table once per deleted row.
CREATE INDEX IF NOT EXISTS idx_singer_songs_song ON singer_songs(song_id);

-- Singer-level preferences as key/value, the shape the metadata table already
-- uses for the same open-ended reason. Created here; first written in stage E
-- (a saved language), so nothing reads it yet.
CREATE TABLE IF NOT EXISTS singer_preferences (
    singer_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    value TEXT,
    PRIMARY KEY (singer_id, key),
    FOREIGN KEY (singer_id) REFERENCES singers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS playlists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL
      REFERENCES singers(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,

    CHECK(length(trim(name)) BETWEEN 1 AND 100),
    UNIQUE(owner_id, name)
);

CREATE TABLE IF NOT EXISTS download_cache (
    song_id INTEGER PRIMARY KEY REFERENCES songs(id) ON DELETE CASCADE,
    fingerprint TEXT NOT NULL,
    last_used INTEGER NOT NULL
);
""" + _PLAYLIST_ENTRIES + """
CREATE INDEX IF NOT EXISTS idx_playlist_songs_song ON playlist_songs(song_id);
"""


class MetadataStatus:
    """Lifecycle of a song's online metadata lookup (songs.metadata_status).

    PENDING (not looked up), SUGGESTED (a lookup returned something, unjudged --
    quality lives in suggested_score, not here) and NO_MATCH are the unsettled
    states. The settled states record who settled the name:

      ACCEPTED   a human let the lookup's answer stand
      MANUAL     a human typed a name of their own
      AUTOMATIC  the machine renamed a fresh download, nobody asked

    AUTOMATIC is kept distinct from ACCEPTED so a machine rename never asserts a
    human review that did not happen; being unblessed, a later re-run may revisit
    it, where the two human states are terminal.
    """

    PENDING = "pending"
    SUGGESTED = "suggested"
    NO_MATCH = "no_match"
    ACCEPTED = "accepted"
    MANUAL = "manual"
    AUTOMATIC = "automatic"


class KaraokeDatabase:
    """Persistent song library backed by SQLite.

    Pure data layer with no filesystem operations. All paths are stored as
    native OS strings (str(path), never as_posix()).
    """

    def __init__(self, db_path: str | None = None) -> None:
        if db_path is None:
            db_path = os.path.join(get_data_directory(), "pikaraoke.db")
        self._db_path = db_path
        # All operations (including reads) share a single connection, so the
        # lock is required for thread safety -- Python's sqlite3.Connection is
        # not thread-safe even with check_same_thread=False. WAL mode benefits
        # crash recovery and write performance; Python-level read concurrency
        # would require separate connections per reader.
        self._lock = threading.Lock()
        self._conn = self._connect()
        self._create_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        # Per-connection, not persisted in the file, so it cannot live in _SCHEMA.
        # Without it the ON DELETE clauses on `plays` are parsed and ignored.
        conn.execute("PRAGMA foreign_keys = ON")
        # So a second writer waits rather than raising "database is locked" once
        # two servers share the file. Idle on a lone, uncontended server.
        conn.execute("PRAGMA busy_timeout = 5000")
        return conn

    def _create_schema(self) -> None:
        # user_version 0 is a fresh DB: no table to alter, just run the schema.
        version = self._conn.execute("PRAGMA user_version").fetchone()[0]
        if version and version < _SCHEMA_VERSION:
            self._migrate(version)
        self._conn.executescript(_SCHEMA)
        with self._conn:
            # Never a literal: re-stamping the old version would re-run the
            # migration and crash on the next launch.
            self._conn.execute(f"PRAGMA user_version = {_SCHEMA_VERSION}")

    def _migrate(self, from_version: int) -> None:
        """Add columns to an existing database, preserving its rows.

        The songs table shipped in 1.20.0 as version 1, and CREATE TABLE IF NOT
        EXISTS is a no-op once it exists, so new columns need ALTER TABLE.
        """
        with self._conn:
            if from_version < 2:
                for table, column, coltype in (
                    ("songs", "suggested_genre", "TEXT"),
                    ("songs", "suggested_year", "INTEGER"),
                    ("songs", "suggested_score", "INTEGER"),
                    ("songs", "metadata_country", "TEXT"),
                    ("songs", "musical_key", "TEXT"),
                    ("songs", "audio_track", "INTEGER"),
                    ("songs", "audio_channel", "TEXT"),
                    ("songs", "loudness_lufs", "REAL"),
                    ("songs", "duration", "INTEGER"),
                    ("plays", "semitones", "INTEGER DEFAULT 0"),
                    # singers is created after this; the reference resolves on write.
                    ("plays", "singer_id", "INTEGER REFERENCES singers(id)"),
                ):
                    # 1.20.0 stamped version 1 before `plays` existed, so a
                    # database can report 1 and not have the table. _SCHEMA
                    # creates it complete straight after this runs.
                    if not self._table_exists(table):
                        continue
                    self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")
            if from_version < 3:
                # The merge tombstone and the reserved avatar path. A v1 database
                # has no singers table yet; _SCHEMA below creates it complete, so
                # only a v2 upgrade alters.
                if self._table_exists("singers"):
                    self._conn.execute(
                        "ALTER TABLE singers ADD COLUMN merged_into INTEGER "
                        "REFERENCES singers(id) ON DELETE CASCADE"
                    )
                    self._conn.execute("ALTER TABLE singers ADD COLUMN avatar_path TEXT")
            if from_version < 4:
                # A v1 database has no sessions table; _SCHEMA creates it complete.
                # COLLATE NOCASE here too: a column added by ALTER defaults to
                # BINARY whatever _SCHEMA says, so without it a migrated database
                # would match room case-sensitively and a fresh one would not.
                if self._table_exists("sessions"):
                    self._conn.execute(
                        "ALTER TABLE sessions ADD COLUMN room TEXT NOT NULL "
                        "DEFAULT 'default' COLLATE NOCASE"
                    )
            if from_version < 5:
                # The CDG -t trim now reuses songs.duration instead of re-probing
                # each play. A row stored before this holds a rounded whole second
                # (SQLite types it 'integer'), which clips the tail, so clear the
                # integer-typed CDG rows to re-probe them once at the exact length.
                self._conn.execute(
                    "UPDATE songs SET duration = NULL WHERE typeof(duration) = 'integer' "
                    "AND (file_path LIKE '%.zip' OR file_path LIKE '%.mp3')"
                )

            if from_version < 7 and self._table_exists("playlist_songs"):
                # SQLite does not begin a transaction automatically for DDL.
                if not self._conn.in_transaction:
                    self._conn.execute("BEGIN")
                self._conn.execute("DROP TABLE IF EXISTS playlist_members")
                self._conn.execute("ALTER TABLE playlist_songs RENAME TO old_entries")
                self._conn.execute(_PLAYLIST_ENTRIES)
                self._conn.execute("""
                    INSERT INTO playlist_songs(playlist_id,song_id,position,added_at)
                    SELECT playlist_id,song_id,position,added_at FROM old_entries
                """)
                self._conn.execute("DROP TABLE old_entries")
                self._conn.execute("PRAGMA user_version = 7")

    def _table_exists(self, name: str) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
        return row is not None

    # ------------------------------------------------------------------
    # Read operations
    # ------------------------------------------------------------------

    def get_all_song_paths(self) -> list[str]:
        """Return all song file paths (unsorted; SongList handles sort order)."""
        with self._lock:
            rows = self._conn.execute("SELECT file_path FROM songs").fetchall()
            return [row[0] for row in rows]

    def get_song_count(self) -> int:
        """Return the total number of songs in the library."""
        with self._lock:
            return self._conn.execute("SELECT COUNT(*) FROM songs").fetchone()[0]

    def get_format(self, file_path: str) -> str | None:
        """Return the format string for a song, or None if not found."""
        with self._lock:
            row = self._conn.execute(
                "SELECT format FROM songs WHERE file_path = ?", (file_path,)
            ).fetchone()
            return row[0] if row else None

    def get_duration(self, file_path: str) -> float | None:
        """Return a song's stored exact duration in seconds, or None if unset or absent.

        Lets a caller skip the probe for a row already filled, so a downloaded
        song is not re-probed when it is then auto-queued.
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT duration FROM songs WHERE file_path = ?", (file_path,)
            ).fetchone()
            return row[0] if row else None

    def get_song_identity(self, file_path: str) -> tuple[int | None, str | None]:
        """Return (song_id, youtube_id) for a path, both None if not found.

        One lookup rather than two: a play records both -- the id as the live
        link to current metadata, the YouTube id as the identity that outlives
        the song being renamed or removed.
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT id, youtube_id FROM songs WHERE file_path = ?", (file_path,)
            ).fetchone()
            return (row[0], row[1]) if row else (None, None)

    def get_paths_by_youtube_ids(self, youtube_ids: list[str]) -> dict[str, str]:
        """Map YouTube IDs to local file paths for those already in the library.

        One indexed query per search page rather than one per result.
        """
        if not youtube_ids:
            return {}
        placeholders = ",".join("?" * len(youtube_ids))
        with self._lock:
            rows = self._conn.execute(
                f"SELECT youtube_id, file_path FROM songs WHERE youtube_id IN ({placeholders})",
                tuple(youtube_ids),
            ).fetchall()
        return {row[0]: row[1] for row in rows}

    # ------------------------------------------------------------------
    # Batch write operations (used by LibraryScanner)
    # ------------------------------------------------------------------

    def insert_songs(self, songs: list[dict]) -> None:
        """Batch-insert song records. Silently ignores duplicate file_paths."""
        with self._lock, self._conn:
            self._conn.executemany(
                """
                INSERT OR IGNORE INTO songs (file_path, youtube_id, format)
                VALUES (:file_path, :youtube_id, :format)
                """,
                songs,
            )

    def update_paths(self, moves: list[tuple[str, str]]) -> None:
        """Batch-update file paths for moved songs.

        Args:
            moves: List of (old_path, new_path) tuples.
        """
        with self._lock, self._conn:
            self._conn.executemany(
                "UPDATE songs SET file_path = ?, updated_at = CURRENT_TIMESTAMP WHERE file_path = ?",
                [(new, old) for old, new in moves],
            )

    def delete_by_paths(self, file_paths: list[str]) -> None:
        """Batch-delete songs by file path."""
        with self._lock, self._conn:
            self._conn.executemany(
                "DELETE FROM songs WHERE file_path = ?",
                [(p,) for p in file_paths],
            )

    def apply_scan_diff(
        self,
        moves: list[tuple[str, str]],
        inserts: list[dict],
        deletes: list[str],
    ) -> None:
        """Apply a complete scan diff atomically in a single transaction."""
        with self._lock, self._conn:
            if moves:
                self._conn.executemany(
                    "UPDATE songs SET file_path = ?, updated_at = CURRENT_TIMESTAMP WHERE file_path = ?",
                    [(new, old) for old, new in moves],
                )
            if inserts:
                self._conn.executemany(
                    """
                    INSERT OR IGNORE INTO songs (file_path, youtube_id, format)
                    VALUES (:file_path, :youtube_id, :format)
                    """,
                    inserts,
                )
            if deletes:
                self._conn.executemany(
                    "DELETE FROM songs WHERE file_path = ?",
                    [(p,) for p in deletes],
                )

    # ------------------------------------------------------------------
    # Single-record write operations (delegate to batch methods)
    # ------------------------------------------------------------------

    def delete_by_path(self, file_path: str) -> None:
        """Delete a single song by file path (UI-triggered delete)."""
        self.delete_by_paths([file_path])

    def update_path(self, old_path: str, new_path: str) -> None:
        """Update a single song's file path (UI-triggered rename)."""
        self.update_paths([(old_path, new_path)])

    def record_confirmed_match(
        self,
        file_path: str,
        *,
        status: str,
        year: int | None,
        genre: str | None,
        score: int,
        country: str,
    ) -> None:
        """Settle a song on a confident online match (see MetadataStatus).

        year/genre take the confirmed values; the suggested_* columns keep the
        same match with its score and storefront as an audit trail.
        """
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE songs SET metadata_status = ?, year = ?, genre = ?, "
                "suggested_year = ?, suggested_genre = ?, suggested_score = ?, "
                "metadata_country = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE file_path = ?",
                (status, year, genre, year, genre, score, country, file_path),
            )

    def set_duration(self, file_path: str, seconds: float) -> None:
        """Store the exact duration in seconds, only if the row has none yet.

        The NULL guard lives here so the several sources that fill a row never
        race each other over the same value. Stored unrounded so the CDG -t trim
        can reuse it; surfaces round it for display.
        """
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE songs SET duration = ? WHERE file_path = ? AND duration IS NULL",
                (seconds, file_path),
            )

    # ------------------------------------------------------------------
    # Metadata (app-level key-value store)
    # ------------------------------------------------------------------

    def get_metadata(self, key: str) -> str | None:
        """Return the value for a metadata key, or None if not set."""
        with self._lock:
            row = self._conn.execute("SELECT value FROM metadata WHERE key = ?", (key,)).fetchone()
            return row[0] if row else None

    def set_metadata(self, key: str, value: str) -> None:
        """Set a metadata key-value pair (upsert)."""
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
                (key, value),
            )

    # ------------------------------------------------------------------
    # Generic access (used by PlayHistoryManager for its own tables)
    # ------------------------------------------------------------------
    #
    # The single connection is shared by every thread and is only safe under
    # self._lock, so managers owning tables outside the song library run their
    # SQL through these rather than reaching for self._conn.

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Hold the shared lock through a read-modify-write operation.

        Use only the yielded connection inside this block. Public helpers
        acquire the same non-reentrant lock.
        """
        with self._lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            yield self._conn

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        """Run a read query and return all rows."""
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        """Run a write statement in a transaction and return its cursor."""
        with self._lock, self._conn:
            return self._conn.execute(sql, params)

    # ------------------------------------------------------------------
    # Backup and restore (durable-table snapshot and whole-graph reload)
    # ------------------------------------------------------------------

    @property
    def schema_version(self) -> int:
        """The schema version this build writes, stamped into every dump."""
        return _SCHEMA_VERSION

    def snapshot_tables(self, table_names: list[str]) -> dict[str, list[dict]]:
        """Read every row of the named tables as plain dicts, ids included."""
        with self._lock:
            return {
                name: [dict(row) for row in self._conn.execute(f"SELECT * FROM {name}").fetchall()]
                for name in table_names
            }

    def replace_tables(self, table_data: dict[str, list[dict]]) -> None:
        """Clear the named tables and reload them from dicts in one transaction.

        Deferred foreign keys let rows load in any order -- including a singer
        whose merged_into points at one not yet inserted -- checked once at
        commit, so a bad dump rolls back and leaves the current data untouched.
        Only columns present in both the dump and the live table are written, so
        an older dump loads with the newer columns at their defaults. Reloading
        each row under its id advances the AUTOINCREMENT sequence past it.
        """
        with self._lock, self._conn:
            self._conn.execute("PRAGMA defer_foreign_keys = ON")
            for name in table_data:
                self._conn.execute(f"DELETE FROM {name}")
            for name, rows in table_data.items():
                live_cols = {row[1] for row in self._conn.execute(f"PRAGMA table_info({name})")}
                for row in rows:
                    cols = [c for c in row if c in live_cols]
                    if not cols:
                        continue
                    columns = ", ".join(cols)
                    placeholders = ", ".join(f":{c}" for c in cols)
                    self._conn.execute(
                        f"INSERT INTO {name} ({columns}) VALUES ({placeholders})",
                        {c: row[c] for c in cols},
                    )

    def clear_all_tables(self) -> None:
        """Empty every table: the whole-database reset.

        Durable metadata, singers and history all go; the identity rows rebuild
        from the media files on the next scan. Deferred foreign keys let the
        tables clear in any order within one transaction.
        """
        with self._lock, self._conn:
            self._conn.execute("PRAGMA defer_foreign_keys = ON")
            names = [
                row[0]
                for row in self._conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%'"
                )
            ]
            for name in names:
                self._conn.execute(f"DELETE FROM {name}")

    # ------------------------------------------------------------------
    # Maintenance
    # ------------------------------------------------------------------

    def check_integrity(self) -> tuple[bool, str]:
        """Run PRAGMA integrity_check. Returns (ok, message)."""
        with self._lock:
            result = self._conn.execute("PRAGMA integrity_check").fetchone()[0]
            return result == "ok", result

    def close(self) -> None:
        """Close the database connection."""
        with self._lock:
            self._conn.close()
