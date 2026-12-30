"""Singers: one row per performer, the id everything saved hangs off."""

import hashlib
import unicodedata
from collections.abc import Callable

from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.password_hashing import hash_password
from pikaraoke.lib.password_hashing import verify_password as verify_hash
from pikaraoke.lib.queue_manager import PLACEHOLDER_SINGERS

# The name is the singer's identity -- plays, favourites and the coming
# name-lock all key on it -- so it is canonicalised to one shape before storage
# or comparison, and a look-alike cannot shadow it. No minimum beyond one
# visible character, so a single ideograph is a valid name.
SINGER_NAME_MAX_LENGTH = 30


def normalize_name(raw: str) -> str:
    """Canonical form of a singer name: the one shape stored and compared.

    NFC (not NFKC, which would rewrite full-width and compatibility CJK), drop
    control and format characters, collapse internal whitespace, trim. Idempotent.
    An empty result is a blank name; callers also reject over SINGER_NAME_MAX_LENGTH.
    """
    text = unicodedata.normalize("NFC", raw)
    # Drop non-whitespace control/format chars (a tab is Cc, but split() below
    # must still see it as a separator, so whitespace is kept through this).
    text = "".join(c for c in text if c.isspace() or unicodedata.category(c) not in ("Cc", "Cf"))
    return " ".join(text.split())


class SingerManager:
    """Owns the `singers` table: one row per performer, keyed by name.

    `singers.name` is the single place a name is stored, and plays point at
    `singers.id`, so every performer query reads the name through the row rather
    than carrying its own copy. The name is NOCASE-unique, so "Mike" and "mike"
    are one singer. A row is created the first time a name sings or stars a song.

    It also owns `singer_songs`, where a singer's favourites and saved keys live,
    keyed on the song's durable identity so both outlive a rename and a
    re-download.
    """

    def __init__(
        self,
        db: KaraokeDatabase,
        events: EventSystem,
        song_display_name: Callable[[str], str],
    ) -> None:
        self.db = db
        self.events = events
        # A song's displayed title from its path -- SongManager.display_name_from_path.
        # A favourite stores it as the label of last resort, matching how plays do,
        # so a favourited local rip and its plays agree on one title.
        self.song_display_name = song_display_name
        self.events.on("song_renamed", self._on_song_renamed)

    def _on_song_renamed(self, song_id: int, title: str) -> None:
        """Keep a renamed song's favourites readable under its new title.

        Scoped to song_id, the live link, so only favourites of a song still in
        the library follow the rename; for a local rip, whose identity is the
        title, this is also what keeps the star attached to it.

        OR IGNORE: a rename can collide two local-rip favourites on the title the
        identity index keys on, and the row still resolves by its song link.
        """
        self.db.execute(
            "UPDATE OR IGNORE singer_songs SET song_title = ? WHERE song_id = ?", (title, song_id)
        )

    def get_or_create(self, name: str, *, refresh_casing: bool = True) -> int:
        """Return the singer id for a name, creating the row on first use.

        A later play under a different casing of the same name refreshes the
        stored casing, so a name renders the way it was most recently sung --
        the behaviour the old _latest_casing() subquery gave, now held in the
        row rather than re-derived on every read.

        A protected name is exempt: its casing is the owner's claim, changed
        only by their own rename, so a play under a different casing cannot
        quietly restyle it.

        refresh_casing is off for a star, which is not a performance and whose
        name may come from another device's cookie.

        Normalised here too, so a caller bypassing the route cannot store an
        uncanonicalised name; NFC keeps case, so casing still refreshes.
        """
        name = normalize_name(name)
        rows = self.db.query(
            "SELECT id, name, secret_hash FROM singers WHERE name = ? COLLATE NOCASE", (name,)
        )
        if rows:
            singer_id, stored = rows[0]["id"], rows[0]["name"]
            protected = bool(rows[0]["secret_hash"])
            if refresh_casing and not protected and stored != name:
                self.db.execute("UPDATE singers SET name = ? WHERE id = ?", (name, singer_id))
            return singer_id
        return self.db.execute("INSERT INTO singers (name) VALUES (?)", (name,)).lastrowid

    def find(self, name: str) -> dict | None:
        """Return a singer row by name, or None when the name has no row yet.

        secret_hash is deliberately not selected: it must never ride along in an
        ordinary identity read.
        """
        name = normalize_name(name)
        rows = self.db.query(
            "SELECT id, name, created_at FROM singers WHERE name = ? COLLATE NOCASE", (name,)
        )
        return dict(rows[0]) if rows else None

    def rename(self, old_name: str, new_name: str) -> bool:
        """Move a singer's row from old_name to new_name; True when a row moved.

        Everything a singer owns -- plays, favourites, preferences -- hangs off
        singers.id, so renaming the one row carries all of it with no further
        writes. A name that has never sung or starred has no row, and the
        caller's queue and now-playing moves are then the whole rename.

        The caller guarantees new_name is free (Karaoke.rename_singer refuses a
        taken target), so this never collides; a change of casing alone updates
        the same row, since new_name resolves back to it under NOCASE.
        """
        old_name = normalize_name(old_name)
        new_name = normalize_name(new_name)
        rows = self.db.query("SELECT id FROM singers WHERE name = ? COLLATE NOCASE", (old_name,))
        if not rows:
            return False
        self.db.execute("UPDATE singers SET name = ? WHERE id = ?", (new_name, rows[0]["id"]))
        return True

    def backfill(self) -> None:
        """Give every pre-singers play a singer_id; the one-time history upgrade.

        Reads only unlinked plays (idx_plays_singer), so it is a no-op once they
        are all linked and safe to run on every start-up. Each name goes through
        get_or_create, so a legacy name is normalised like every live path -- a
        raw copy would split from later plays -- taking the latest casing, oldest
        play first.
        """
        rows = self.db.query(
            "SELECT performer, MAX(id) AS latest_id FROM plays "
            "WHERE singer_id IS NULL GROUP BY performer ORDER BY latest_id"
        )
        for row in rows:
            singer_id = self.get_or_create(row["performer"])
            self.db.execute(
                "UPDATE plays SET singer_id = ? WHERE performer = ? AND singer_id IS NULL",
                (singer_id, row["performer"]),
            )

    # ------------------------------------------------------------------
    # Favourites and saved keys
    # ------------------------------------------------------------------

    def _find_song_row(
        self, singer_id: int, song_id: int | None, youtube_id: str | None, title: str
    ) -> dict | None:
        """Find a singer's row for one song, by its most stable key.

        A YouTube song matches on its id; a local rip on its live song link or
        stored title (link first), so a rename or title-tidy toggle cannot hide
        it while a repeat star still upserts on the title the index keys on.
        """
        if youtube_id:
            rows = self.db.query(
                "SELECT id, starred, semitones FROM singer_songs "
                "WHERE singer_id = ? AND youtube_id = ?",
                (singer_id, youtube_id),
            )
        else:
            rows = self.db.query(
                "SELECT id, starred, semitones FROM singer_songs "
                "WHERE singer_id = ? AND youtube_id IS NULL "
                "AND (song_id = ? OR song_title = ? COLLATE NOCASE) "
                "ORDER BY (song_id = ?) DESC LIMIT 1",
                (singer_id, song_id, title, song_id),
            )
        return dict(rows[0]) if rows else None

    def add_favourite(self, name: str, song_path: str) -> None:
        """Star a song for a singer, creating the singer row on first use.

        Idempotent: starring an already-starred song refreshes the live link and
        title and leaves one row. The song_id and youtube_id are re-read each
        time so a star placed before a re-download picks up the new library row.

        A path not in the library is ignored, so an open route cannot grow the
        table with rows no view can surface.
        """
        song_id, youtube_id = self.db.get_song_identity(song_path)
        if song_id is None:
            return
        title = self.song_display_name(song_path)
        singer_id = self.get_or_create(name, refresh_casing=False)
        existing = self._find_song_row(singer_id, song_id, youtube_id, title)
        if existing:
            self.db.execute(
                "UPDATE singer_songs SET starred = 1, song_id = ?, song_title = ? WHERE id = ?",
                (song_id, title, existing["id"]),
            )
        else:
            self.db.execute(
                "INSERT INTO singer_songs (singer_id, song_id, youtube_id, song_title, starred) "
                "VALUES (?, ?, ?, ?, 1)",
                (singer_id, song_id, youtube_id, title),
            )

    def remove_favourite(self, name: str, song_path: str) -> None:
        """Clear a singer's star on a song.

        The row survives when a saved key is still on it, and is deleted
        otherwise. A name or song that was never starred is a no-op.
        """
        singer = self.find(name)
        if singer is None:
            return
        song_id, youtube_id = self.db.get_song_identity(song_path)
        title = self.song_display_name(song_path)
        existing = self._find_song_row(singer["id"], song_id, youtube_id, title)
        if existing is None:
            return
        if existing["semitones"] is None:
            self.db.execute("DELETE FROM singer_songs WHERE id = ?", (existing["id"],))
        else:
            self.db.execute("UPDATE singer_songs SET starred = 0 WHERE id = ?", (existing["id"],))

    def get_favourite_paths(self, name: str) -> set[str]:
        """Return the current library paths of a singer's starred songs.

        Resolved by youtube_id first, so a re-downloaded song comes back by
        itself, then by the live song link for a local rip. A starred song no
        longer in the library resolves to nothing and drops out, so a caller can
        read membership as "in the library and starred by this singer".
        """
        singer = self.find(name)
        if singer is None:
            return set()
        rows = self.db.query(
            """
            SELECT s.file_path
            FROM singer_songs ss
            JOIN songs s ON (ss.youtube_id IS NOT NULL AND s.youtube_id = ss.youtube_id)
                         OR (ss.youtube_id IS NULL AND s.id = ss.song_id)
            WHERE ss.singer_id = ? AND ss.starred = 1
            """,
            (singer["id"],),
        )
        return {row["file_path"] for row in rows}

    def get_saved_key(self, name: str, song_path: str) -> int:
        """The key this singer last chose for this song; 0 when none is saved.

        A name with no singer row -- never sung, never starred -- has nothing
        saved, as does a song out of the library.
        """
        singer = self.find(name)
        if singer is None:
            return 0
        song_id, youtube_id = self.db.get_song_identity(song_path)
        if song_id is None:
            return 0
        title = self.song_display_name(song_path)
        row = self._find_song_row(singer["id"], song_id, youtube_id, title)
        if row is None or row["semitones"] is None:
            return 0
        return row["semitones"]

    def save_key(self, name: str, song_path: str, semitones: int) -> None:
        """Remember the key this singer wants this song in, overwriting any saved one.

        Key 0 is no memory rather than a stored zero, so clearing a key deletes
        the row unless it is also starred -- the rule remove_favourite applies
        from the other side. The randomizer's name is the system's, not a
        performer's, so it saves nothing.
        """
        if normalize_name(name).lower() in PLACEHOLDER_SINGERS:
            return
        song_id, youtube_id = self.db.get_song_identity(song_path)
        if song_id is None:
            return
        title = self.song_display_name(song_path)
        singer = self.find(name)
        existing = self._find_song_row(singer["id"], song_id, youtube_id, title) if singer else None
        if existing is None:
            if semitones == 0:
                return
            singer_id = singer["id"] if singer else self.get_or_create(name, refresh_casing=False)
            self.db.execute(
                "INSERT INTO singer_songs (singer_id, song_id, youtube_id, song_title, semitones) "
                "VALUES (?, ?, ?, ?, ?)",
                (singer_id, song_id, youtube_id, title, semitones),
            )
        elif semitones == 0 and not existing["starred"]:
            self.db.execute("DELETE FROM singer_songs WHERE id = ?", (existing["id"],))
        else:
            self.db.execute(
                "UPDATE singer_songs SET semitones = ?, song_id = ?, song_title = ? WHERE id = ?",
                (semitones or None, song_id, title, existing["id"]),
            )

    # ------------------------------------------------------------------
    # Preferences: the interface language, kept against the name
    # ------------------------------------------------------------------

    def get_language(self, name: str) -> str | None:
        """This singer's saved interface language, or None when they follow the host."""
        singer = self.find(name)
        if singer is None:
            return None
        rows = self.db.query(
            "SELECT value FROM singer_preferences WHERE singer_id = ? AND key = 'language'",
            (singer["id"],),
        )
        return rows[0]["value"] if rows else None

    def set_language(self, name: str, language: str) -> None:
        """Save this singer's interface language; an empty value clears it to the host default."""
        singer_id = self.get_or_create(name, refresh_casing=False)
        if language:
            self.db.execute(
                "INSERT OR REPLACE INTO singer_preferences (singer_id, key, value) "
                "VALUES (?, 'language', ?)",
                (singer_id, language),
            )
        else:
            self.db.execute(
                "DELETE FROM singer_preferences WHERE singer_id = ? AND key = 'language'",
                (singer_id,),
            )

    # ------------------------------------------------------------------
    # The name lock: an optional password that claims a username
    # ------------------------------------------------------------------

    def _lock_row(self, name: str) -> dict | None:
        # The one place secret_hash is read, so find() and get_roster() never do.
        name = normalize_name(name)
        rows = self.db.query(
            "SELECT id, secret_hash FROM singers "
            "WHERE name = ? COLLATE NOCASE AND merged_into IS NULL",
            (name,),
        )
        return dict(rows[0]) if rows else None

    def is_protected(self, name: str) -> bool:
        """Whether a name carries a password lock."""
        row = self._lock_row(name)
        return bool(row and row["secret_hash"])

    def set_password(self, name: str, password: str) -> int:
        """Claim a name with a password, creating the row; returns the singer id."""
        singer_id = self.get_or_create(name, refresh_casing=False)
        self.db.execute(
            "UPDATE singers SET secret_hash = ? WHERE id = ?", (hash_password(password), singer_id)
        )
        return singer_id

    def verify_password(self, name: str, password: str) -> int | None:
        """The singer id when the password matches the name's lock, else None."""
        row = self._lock_row(name)
        if row is None or not row["secret_hash"]:
            return None
        return row["id"] if verify_hash(password, row["secret_hash"]) else None

    def clear_password(self, name: str) -> bool:
        """Drop a name's lock, keeping the singer and data; True if one was cleared."""
        row = self._lock_row(name)
        if row is None or not row["secret_hash"]:
            return False
        self.db.execute("UPDATE singers SET secret_hash = NULL WHERE id = ?", (row["id"],))
        return True

    def session_token(self, singer_id: int) -> str | None:
        """A digest of the current lock, or None when unprotected.

        Derived from secret_hash, not stored, so changing or clearing the password
        rotates it and logs other devices out -- no column, and the hash never leaves.
        """
        rows = self.db.query("SELECT secret_hash FROM singers WHERE id = ?", (singer_id,))
        if not rows or not rows[0]["secret_hash"]:
            return None
        return hashlib.sha256(rows[0]["secret_hash"].encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------
    # The roster, merge and delete (the admin Singers page)
    # ------------------------------------------------------------------

    def get_roster(self) -> list[dict]:
        """Every singer with play count, added date and merge status, for the admin page.

        Named columns, never SELECT *, so secret_hash never leaves the database.
        A tombstone carries the surviving name to show "merged into Dave".
        """
        rows = self.db.query("""
            SELECT s.id,
                   s.name,
                   s.merged_into,
                   surv.name AS merged_into_name,
                   -- A computed flag, never the hash itself: enough to draw a lock
                   -- icon and offer clear-lock, nothing the row could leak.
                   s.secret_hash IS NOT NULL AS protected,
                   COUNT(p.id) AS play_count,
                   -- Stored UTC, shown wall-clock, converted here in SQL.
                   datetime(s.created_at, 'localtime') AS added
            FROM singers s
            LEFT JOIN plays p ON p.singer_id = s.id
            LEFT JOIN singers surv ON surv.id = s.merged_into
            GROUP BY s.id
            ORDER BY s.name COLLATE NOCASE
            """)
        roster = []
        for row in rows:
            singer = dict(row)
            # SQLite gives a bare 0/1 for the IS NOT NULL test; the page wants a bool.
            singer["protected"] = bool(singer["protected"])
            # Randomizer and Pikaraoke are the system's own names, not people: the
            # page excludes them from merge and delete, as rename already does.
            singer["is_system"] = singer["name"].lower() in PLACEHOLDER_SINGERS
            roster.append(singer)
        return roster

    def merged_into_name(self, name: str) -> str | None:
        """The surviving name when `name` is a merge tombstone, else None.

        The enqueue and favourite paths read this to turn a stranded device away
        rather than let it re-fork a fresh row under the retired name.
        """
        name = normalize_name(name)
        rows = self.db.query(
            "SELECT surv.name AS survivor FROM singers loser "
            "JOIN singers surv ON surv.id = loser.merged_into "
            "WHERE loser.name = ? COLLATE NOCASE",
            (name,),
        )
        return rows[0]["survivor"] if rows else None

    def _active_row(self, name: str) -> dict | None:
        """A live singer row (id) by name, or None when absent or a tombstone."""
        name = normalize_name(name)
        rows = self.db.query(
            "SELECT id FROM singers WHERE name = ? COLLATE NOCASE AND merged_into IS NULL",
            (name,),
        )
        return dict(rows[0]) if rows else None

    def merge(self, loser_name: str, survivor_name: str) -> bool:
        """Repoint the loser's data onto the survivor and tombstone the loser row.

        UPDATE OR IGNORE so a favourite or preference the survivor already holds
        wins the clash; the loser's duplicate is left orphaned until its delete
        cascades it away. The loser is tombstoned, not deleted, so a device still
        on the old name is caught rather than re-forking it. Returns False unless
        both names are live, distinct singers.
        """
        loser = self._active_row(loser_name)
        survivor = self._active_row(survivor_name)
        if loser is None or survivor is None or loser["id"] == survivor["id"]:
            return False
        loser_id, survivor_id = loser["id"], survivor["id"]
        with self.db.transaction() as conn:
            conn.execute("UPDATE plays SET singer_id = ? WHERE singer_id = ?", (survivor_id, loser_id))
            for table in ("singer_songs", "singer_preferences"):
                conn.execute(
                    f"UPDATE OR IGNORE {table} SET singer_id = ? WHERE singer_id = ?",
                    (survivor_id, loser_id),
                )
            self._merge_playlists(conn, loser_id, survivor_id)
            conn.execute("UPDATE singers SET merged_into = ? WHERE id = ?", (survivor_id, loser_id))
        return True

    @staticmethod
    def _merge_playlists(conn, loser_id: int, survivor_id: int) -> None:
        """Keep both sets of lists even when the two singers used the same title."""
        for row in conn.execute(
            "SELECT id, name FROM playlists WHERE owner_id = ?", (loser_id,)
        ).fetchall():
            title = row["name"]
            number = 1
            while conn.execute(
                "SELECT 1 FROM playlists WHERE owner_id = ? AND name = ?", (survivor_id, title)
            ).fetchone():
                number += 1
                suffix = f" ({number})"
                title = row["name"][:100 - len(suffix)] + suffix
            conn.execute(
                "UPDATE playlists SET owner_id = ?, name = ? WHERE id = ?",
                (survivor_id, title, row["id"]),
            )
        conn.execute(
            "UPDATE playlist_songs SET added_by = ? WHERE added_by = ?", (survivor_id, loser_id)
        )
        # A surviving membership wins conflicts. An owner needs no membership.
        conn.execute(
            "UPDATE OR IGNORE playlist_members SET singer_id = ? WHERE singer_id = ?",
            (survivor_id, loser_id),
        )
        conn.execute(
            """DELETE FROM playlist_members WHERE singer_id = ? OR
               (singer_id = ? AND playlist_id IN (SELECT id FROM playlists WHERE owner_id = ?))""",
            (loser_id, survivor_id, survivor_id),
        )

    def delete_singer(self, name: str) -> bool:
        """Remove a singer row, cascading its favourites, preferences and tombstones.

        The caller clears the singer's plays first (Karaoke.delete_singer): a
        play still pointing here blocks the delete, plays.singer_id having no
        delete-cascade, so a singer's history is destroyed only by that
        deliberate act rather than swept up here. A system name is refused, as
        merge refuses it. Deleting a survivor sweeps the tombstones that point
        at it. Returns True when a row was removed.
        """
        name = normalize_name(name)
        if name.lower() in PLACEHOLDER_SINGERS:
            return False
        cursor = self.db.execute("DELETE FROM singers WHERE name = ? COLLATE NOCASE", (name,))
        return cursor.rowcount > 0
