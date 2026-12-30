"""Size budget for completed library media. Only our own downloads are disposable."""

import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from pikaraoke.lib.library_scanner import build_song_record
from pikaraoke.lib.song_list import SongList

LIMIT_BYTES = 30_000_000_000
MEDIA = SongList.VALID_EXTENSIONS | {".cdg", ".mcg", ".ass"}


class CacheFull(Exception):
    """Not enough space can be freed without touching protected files."""


def fingerprint(info):
    # Protect a manually replaced/edited file at a previously cached path.
    return f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}"


class DownloadCache:
    def __init__(self, db, library, in_use, playback_lock, limit=LIMIT_BYTES):
        self.db = db
        self.library = library
        self.root = Path(library.download_path).resolve()
        self.in_use = in_use
        self.playback_lock = playback_lock
        self.writer = Lock()
        self.limit = limit

    def played(self, song_id):
        self.db.execute(
            "UPDATE download_cache SET last_used = ? WHERE song_id = ?",
            (time.time_ns(), song_id),
        )

    def _usage(self):
        total = 0
        for folder, dirs, names in os.walk(self.root):
            dirs[:] = [d for d in dirs if not d.startswith(".pika-stage-")]
            for name in names:
                path = Path(folder, name)
                if path.suffix.lower() in MEDIA:
                    try:
                        total += path.lstat().st_size
                    except FileNotFoundError:
                        continue
        return total

    def _eligible(self, row):
        path = Path(row["file_path"])
        try:
            info = path.lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or path.resolve().parent != self.root
                or fingerprint(info) != row["fingerprint"]
                or self.in_use(str(path))
            ):
                return 0
            return info.st_size
        except OSError:
            return 0

    def _make_room(self, size):
        needed = self._usage() + size - self.limit
        if needed <= 0:
            return
        victims = []
        for row in self.db.query("""
            SELECT s.file_path, c.fingerprint FROM download_cache c
            JOIN songs s ON s.id = c.song_id ORDER BY c.last_used, c.song_id
        """):
            freed = self._eligible(row)
            if freed:
                victims.append(row)
                needed -= freed
                if needed <= 0:
                    break
        if needed > 0:
            raise CacheFull("Song storage full. No safe space for this download.")
        for row in victims:
            if not self._eligible(row):
                raise CacheFull("Song library changed during cleanup. Retry the download.")
            path = row["file_path"]
            os.unlink(path)
            self.library.songs.remove(path)
            self.db.delete_by_path(path)

    @contextmanager
    def reserve(self, size):
        """Serialize final writes, keeping the playback lock only during eviction."""
        with self.writer:
            with self.playback_lock:
                self._make_room(size)
            yield

    def install(self, directory, final_path, video_id):
        """Accept only a verified new file from this download's private staging area."""
        source = Path(final_path) if final_path else None
        if not source or not source.is_file():
            found = self.library.songs.find_by_id(directory, video_id)
            source = Path(found) if found else None
        if (
            not source
            or source.is_symlink()
            or source.resolve().parent != Path(directory).resolve()
            or not self.library.songs.is_valid_song(str(source))
            or build_song_record(str(source))["youtube_id"] != video_id
        ):
            raise CacheFull("No valid output in the download staging folder.")
        destination = Path(self.library.download_path, source.name)
        info = source.stat()
        if info.st_size <= 0 or info.st_size > self.limit:
            raise CacheFull("Empty download or song larger than the storage budget.")
        if os.path.lexists(destination):
            raise CacheFull("A file with this name already exists.")
        with self.reserve(info.st_size):
            # Same filesystem. A hard link cannot overwrite an existing destination.
            os.link(source, destination)
            source.unlink()
            self.db.insert_songs([build_song_record(str(destination))])
            self.db.execute(
                """INSERT OR REPLACE INTO download_cache(song_id, fingerprint, last_used)
                   SELECT id, ?, ? FROM songs WHERE file_path = ?""",
                (fingerprint(info), time.time_ns(), str(destination)),
            )
        return str(destination)
