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

    def get_playlists(self, singer_id: int, playlist_id: int | None = None) -> list[dict]:
        rows = self.db.query(
            """SELECT p.*, COUNT(ps.id) AS song_count FROM playlists p
               LEFT JOIN playlist_songs ps ON ps.playlist_id = p.id
               WHERE p.owner_id = ? AND (? IS NULL OR p.id = ?)
               GROUP BY p.id ORDER BY p.updated_at DESC, p.id DESC""",
            (singer_id, playlist_id, playlist_id),
        )
        return [dict(row) for row in rows]

    def get_playlist(self, playlist_id: int, singer_id: int) -> dict | None:
        rows = self.get_playlists(singer_id, playlist_id)
        return rows[0] if rows else None

    def rename_playlist(self, playlist_id: int, owner_id: int, name: str) -> bool:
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
        return (
            conn.execute(
                "SELECT 1 FROM playlists WHERE id=? AND owner_id=?", (playlist_id, singer_id)
            ).fetchone()
            is not None
        )

    def get_songs(self, playlist_id: int, singer_id: int) -> list[dict] | None:
        """Resolve downloaded entries against the current library on every read."""
        rows = self.db.query(
            """
            SELECT ps.id AS entry_id, s.id AS song_id, s.file_path, ps.youtube_id,
                   ps.label, ps.position, ps.added_at
            FROM playlists p
            LEFT JOIN playlist_songs ps ON ps.playlist_id = p.id
            LEFT JOIN songs s ON s.id = COALESCE(ps.song_id, (
                SELECT MIN(id) FROM songs WHERE youtube_id = ps.youtube_id
            ))
            WHERE p.id = ? AND p.owner_id = ?
            ORDER BY ps.position
            """,
            (playlist_id, singer_id),
        )
        if not rows:
            return None
        return [dict(row) for row in rows if row["entry_id"] is not None]

    @staticmethod
    def _touch(conn: sqlite3.Connection, playlist_id: int) -> None:
        conn.execute(
            "UPDATE playlists SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (playlist_id,),
        )

    def add_song(self, playlist_id: int, singer_id: int, song_id: int) -> bool:
        return self._append(playlist_id, singer_id, song_id, None, None)

    def add_video(self, playlist_id: int, singer_id: int, video_id: str, title: str) -> bool:
        return self._append(playlist_id, singer_id, None, video_id, title)

    def _append(self, playlist_id, singer_id, song_id, video_id, label) -> bool:
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            if song_id is not None:
                row = conn.execute(
                    "SELECT youtube_id, file_path FROM songs WHERE id=?", (song_id,)
                ).fetchone()
                if not row:
                    return False
                if row["youtube_id"]:
                    video_id, label = row["youtube_id"], row["file_path"].split("/")[-1]
                    song_id = None
            if (
                video_id
                and conn.execute(
                    """SELECT 1 FROM playlist_songs ps JOIN songs s ON s.id = ps.song_id
                   WHERE ps.playlist_id=? AND s.youtube_id=?""",
                    (playlist_id, video_id),
                ).fetchone()
            ):
                return False
            result = conn.execute(
                """INSERT INTO playlist_songs(playlist_id, song_id, youtube_id, label, position)
                   VALUES (?, ?, ?, ?, (SELECT COALESCE(MAX(position)+1,0)
                                        FROM playlist_songs WHERE playlist_id=?))
                   ON CONFLICT DO NOTHING""",
                (playlist_id, song_id, video_id, label, playlist_id),
            )
            if result.rowcount:
                self._touch(conn, playlist_id)
            return bool(result.rowcount)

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
            "UPDATE playlist_songs SET position = ? WHERE playlist_id = ? AND id = ?",
            ((index, playlist_id, entry_id) for index, entry_id in enumerate(ids)),
        )
        PlaylistManager._touch(conn, playlist_id)

    @staticmethod
    def _ordered_ids(conn: sqlite3.Connection, playlist_id: int) -> list[int]:
        return [
            row[0]
            for row in conn.execute(
                "SELECT id FROM playlist_songs WHERE playlist_id = ? ORDER BY position",
                (playlist_id,),
            )
        ]

    def remove_song(self, playlist_id: int, singer_id: int, entry_id: int) -> bool:
        """Remove only this playlist entry and close any gaps."""
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            deleted = conn.execute(
                "DELETE FROM playlist_songs WHERE playlist_id = ? AND id = ?",
                (playlist_id, entry_id),
            )
            if not deleted.rowcount:
                return False
            self._apply_order(conn, playlist_id, self._ordered_ids(conn, playlist_id))
            return True

    def reorder_songs(
        self,
        playlist_id: int,
        singer_id: int,
        entry_ids: list[int],
        *,
        previous: list[int] | None = None,
    ) -> bool:
        """Require a complete permutation so a stale client cannot drop a new song."""
        with self.db.transaction() as conn:
            if not self._owns(conn, playlist_id, singer_id):
                return False
            current = self._ordered_ids(conn, playlist_id)
            if previous is not None and previous != current:
                raise ValueError("Song order changed. Refresh and try again.")
            if (
                not isinstance(entry_ids, list)
                or any(type(value) is not int for value in entry_ids)
                or len(entry_ids) != len(current)
                or set(entry_ids) != set(current)
            ):
                raise ValueError("Supply each current entry ID exactly once")
            if entry_ids != current:
                self._apply_order(conn, playlist_id, entry_ids)
            return True
