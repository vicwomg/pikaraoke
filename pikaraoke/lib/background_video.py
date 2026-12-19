"""Choosing which background video the splash screen plays."""

import os
import random

# The set every target browser plays. .mov is h264 in a QuickTime container
# often enough to be tempting and fails often enough outside Safari to become a
# support question; .mkv and .avi are not browser formats.
VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm")


def video_choices(path: str | None, limit: int = 50) -> list[str]:
    """The videos at `path` the splash screen picks one of each time it idles.

    Resolved as the page renders, never per request: the route answers range
    requests, so choosing per request would serve one video's bytes against
    another video's length. Shuffled before the limit is applied so a folder
    larger than it does not always offer the same videos.
    """
    if path is None or not os.path.exists(path):
        return []
    names = [os.path.basename(path)] if os.path.isfile(path) else os.listdir(path)
    videos = [name for name in names if name.lower().endswith(VIDEO_EXTENSIONS)]
    random.shuffle(videos)
    return videos[:limit]


def _curated_cdg_root() -> str:
    """Where a shipped CDG background set would live. PiKaraoke bundles none, so
    this is normally empty; the feature is driven by a room's own folder."""
    return os.path.join(os.path.dirname(__file__), "..", "static", "video", "cdg")


def cdg_background_dir(custom_dir: str | None) -> str:
    """The directory CDG background clips are picked and served from.

    A room's own folder, set with --cdg-bg-video-path; without it there is
    nothing to show, since no clips ship. The browser scales and loops whatever
    it finds, so no size or codec gate is needed: an unplayable clip fails the
    same way an idle background does.
    """
    if custom_dir and os.path.isdir(custom_dir):
        return custom_dir
    return _curated_cdg_root()


def pick_cdg_background(custom_dir: str | None = None, exclude: str | None = None) -> str | None:
    """Pick one clip to loop behind CDG lyrics, or None if the folder is empty.

    `exclude` is the clip played last: it is dropped from the draw so the same
    background does not run twice running, unless it is the only one there.
    """
    choices = video_choices(cdg_background_dir(custom_dir))
    if not choices:
        return None
    return next((c for c in choices if c != exclude), choices[0])
