"""Personal playlists. The caller must resolve the signed-in singer server-side."""

import sqlite3

from pikaraoke.lib.karaoke_database import KaraokeDatabase


class PlaylistManager:
    def __init__(self, db: KaraokeDatabase):
        self.db = db

    @staticmethod
    def _validate_name(name: str) -> str:
        name = name.strip()
        if not 1 <= len(name) <= 100:
            raise ValueError("Playlist name must be between 1-100 characters")
        return name

    def create_playlist(self, owner_id: int, name: str) -> int:
        name = self._validate_name(name)
        cursor = self.db.execute(
            "INSERT INTO playlists (owner_id, name) VALUES (?, ?)",
            (owner_id, name),
        )

        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def get_playlists(self, owner_id: int) -> list[dict]:
        rows = self.db.query(
            """
            SELECT p.*, COUNT(ps.song_id) AS song_count
            FROM playlists p
            LEFT JOIN playlist_songs ps ON p.id = ps.playlist_id
            WHERE p.owner_id = ?
            GROUP BY p.id
            ORDER BY p.updated_at DESC, p.id DESC
            """,
            (owner_id,),
        )

        return [dict(row) for row in rows]

    def get_playlist(self, playlist_id: int, owner_id: int) -> dict | None:
        rows = self.db.query(
            "SELECT * FROM playlists WHERE id = ? AND owner_id = ?",
            (playlist_id, owner_id),
        )

        return dict(rows[0]) if rows else None

    def rename_playlist(
        self, playlist_id: int, owner_id: int, name: str
    ) -> bool:
        name = self._validate_name(name)

        cursor = self.db.execute(
            """
            UPDATE playlists
            SET name = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND owner_id = ?
            """,
            (name, playlist_id, owner_id),
        )

        return cursor.rowcount > 0

    def delete_playlist(self, playlist_id: int, owner_id: int) -> bool:
        cursor = self.db.execute(
            "DELETE FROM playlists WHERE id = ? AND owner_id = ?",
            (playlist_id, owner_id),
        )

        return cursor.rowcount > 0

    @staticmethod
    def _owns(conn: sqlite3.Connection, playlist_id: int, singer_id: int) -> bool:
        return conn.execute(
            "SELECT 1 FROM playlists WHERE id = ? AND owner_id = ?",
            (playlist_id, singer_id),
        ).fetchone() is not None

    def is_owner(self, playlist_id: int, singer_id: int) -> bool:
        return self.get_playlist(playlist_id, singer_id) is not None

    def get_songs(self, playlist_id: int, singer_id: int) -> list[dict] | None:
        """Return ordered library tracks, [] if empty, None if inaccessible."""
        rows = self.db.query(
            """
            SELECT s.id AS song_id, s.title, s.artist, s.file_path, s.duration,
                   ps.position, ps.added_by, ps.added_at
            FROM playlists p
            LEFT JOIN playlist_songs ps ON ps.playlist_id = p.id
            LEFT JOIN songs s ON s.id = ps.song_id
            WHERE p.id = ? AND p.owner_id = ?
            ORDER BY ps.position
            """,
            (playlist_id, singer_id),
        )
        if not rows:
            return None
        return [dict(row) for row in rows if row["song_id"] is not None]

    @staticmethod
    def _touch(conn: sqlite3.Connection, playlist_id: int) -> None:
        conn.execute(
            "UPDATE playlists SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (playlist_id,),
        )

    def add_song(self, playlist_id: int, singer_id: int, song_id: int) -> bool:
        """Append an existing library song once. Return False if unchanged."""
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            result = conn.execute(
                """
                INSERT INTO playlist_songs (playlist_id, song_id, added_by, position)
                SELECT ?, id, ?, COALESCE((
                    SELECT MAX(position) + 1 FROM playlist_songs WHERE playlist_id = ?
                ), 0)
                FROM songs WHERE id = ?
                ON CONFLICT(playlist_id, song_id) DO NOTHING
                """,
                (playlist_id, singer_id, playlist_id, song_id),
            )
            if not result.rowcount:
                return False
            self._touch(conn, playlist_id)
            return True

    @staticmethod
    def _apply_order(conn: sqlite3.Connection, playlist_id: int, ids: list[int]) -> None:
        # Move all positions above their current range before swapping unique slots.
        conn.execute(
            """
            UPDATE playlist_songs SET position = position + (
                SELECT MAX(position) + 1 FROM playlist_songs WHERE playlist_id = ?
            ) WHERE playlist_id = ?
            """,
            (playlist_id, playlist_id),
        )
        conn.executemany(
            "UPDATE playlist_songs SET position = ? WHERE playlist_id = ? AND song_id = ?",
            ((index, playlist_id, song_id) for index, song_id in enumerate(ids)),
        )
        PlaylistManager._touch(conn, playlist_id)

    @staticmethod
    def _ordered_ids(conn: sqlite3.Connection, playlist_id: int) -> list[int]:
        return [row[0] for row in conn.execute(
            "SELECT song_id FROM playlist_songs WHERE playlist_id = ? ORDER BY position",
            (playlist_id,),
        )]

    def remove_song(self, playlist_id: int, singer_id: int, song_id: int) -> bool:
        """Remove only this playlist entry and close any gaps."""
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            deleted = conn.execute(
                "DELETE FROM playlist_songs WHERE playlist_id = ? AND song_id = ?",
                (playlist_id, song_id),
            )
            if not deleted.rowcount:
                return False
            self._apply_order(conn, playlist_id, self._ordered_ids(conn, playlist_id))
            return True

    def reorder_songs(self, playlist_id: int, singer_id: int, song_ids: list[int]) -> bool:
        """Require a complete permutation so a stale client cannot drop a new song."""
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            current = self._ordered_ids(conn, playlist_id)
            if (
                not isinstance(song_ids, list)
                or any(type(value) is not int for value in song_ids)
                or len(song_ids) != len(current)
                or set(song_ids) != set(current)
            ):
                raise ValueError("Supply each current song ID exactly once")
            if song_ids != current:
                self._apply_order(conn, playlist_id, song_ids)
            return True
