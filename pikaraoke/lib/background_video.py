"""Choosing background media: splash-screen videos, and CDG backgrounds."""

import logging
import os
import random
from typing import Literal, NamedTuple

import ffmpeg

# The set every target browser plays. .mov is h264 in a QuickTime container
# often enough to be tempting and fails often enough outside Safari to become a
# support question; .mkv and .avi are not browser formats.
VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm")

# Still images every target browser renders. A still skips the second video
# decode a clip costs, so it is the CDG background a weak client can run.
IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")


class CdgBackground(NamedTuple):
    """A CDG background: its filename and kind, which picks the client layer."""

    name: str
    kind: Literal["video", "image"]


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


def _media_kind(name: str) -> Literal["video", "image"] | None:
    """How a file would render behind CDG lyrics, or None if it cannot."""
    lower = name.lower()
    if lower.endswith(VIDEO_EXTENSIONS):
        return "video"
    if lower.endswith(IMAGE_EXTENSIONS):
        return "image"
    return None


def media_choices(path: str | None, limit: int = 50) -> list[CdgBackground]:
    """The images and videos at `path` eligible as a CDG background.

    Shuffled before the limit like `video_choices`, so a folder larger than the
    limit still gives every item its turn across page renders.
    """
    if path is None or not os.path.exists(path):
        return []
    names = [os.path.basename(path)] if os.path.isfile(path) else os.listdir(path)
    media = [CdgBackground(name, kind) for name in names if (kind := _media_kind(name))]
    random.shuffle(media)
    return media[:limit]


def _curated_cdg_root() -> str:
    """Where a shipped CDG background set would live. PiKaraoke bundles none, so
    this is normally empty; the feature is driven by a room's own folder."""
    return os.path.join(os.path.dirname(__file__), "..", "static", "video", "cdg")


def cdg_background_dir(custom_dir: str | None) -> str:
    """The directory CDG background media is picked and served from.

    A room's own folder, set with --cdg-bg-media-path; nothing ships. The client
    tolerates anything, so no size or codec gate is needed: an unplayable file
    just shows no background, the way an idle screen does.
    """
    if custom_dir and os.path.isdir(custom_dir):
        return custom_dir
    return _curated_cdg_root()


def pick_cdg_background(
    custom_dir: str | None = None, exclude: str | None = None
) -> CdgBackground | None:
    """Pick one item to show behind CDG lyrics, or None if the folder is empty.

    `exclude` is the filename shown last: it is dropped from the draw so the
    same background does not run twice running, unless it is the only one there.
    """
    choices = media_choices(cdg_background_dir(custom_dir))
    if not choices:
        return None
    return next((c for c in choices if c.name != exclude), choices[0])


# Fed into the live encode, so it must decode fast enough to keep that above
# real-time. A clip decodes and composites every frame, so it is admitted only
# at the output resolution and a cheap codec - a 4K or AV1/VP9/HEVC clip would
# stall startup. A still decodes once and is scaled to the output a single time
# (see _cdg_background_input), so its resolution does not bind the encode; it is
# capped only so a huge raster cannot exhaust memory on a 1GB Pi at song start.
# The client path needs none of this: it just shows nothing for a file it cannot
# play.
_SERVER_OUTPUT_RESOLUTION = (1920, 1080)
_SERVER_VIDEO_CODECS = frozenset({"h264"})
_SERVER_IMAGE_CODECS = frozenset({"mjpeg", "png", "webp", "gif", "bmp"})
# 4K. Past this a still gains nothing after the downscale to 1080p and only
# costs decode memory and startup latency.
_SERVER_IMAGE_MAX_PIXELS = 3840 * 2160


def _is_server_compositable(abs_path: str, kind: Literal["video", "image"]) -> bool:
    """Whether media is safe to composite into the live server-side CDG encode.

    A clip must already be 1920x1080 and a cheap codec, so every frame
    composites with no per-frame scale. A still is scaled to the output once, so
    only its codec and a sane size are checked.
    """
    try:
        streams = ffmpeg.probe(abs_path)["streams"]
    except Exception:
        logging.debug("CDG background probe failed for %s", abs_path)
        return False
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        return False
    width, height = video.get("width"), video.get("height")
    if kind == "image":
        if video.get("codec_name") not in _SERVER_IMAGE_CODECS:
            return False
        return bool(width and height) and width * height <= _SERVER_IMAGE_MAX_PIXELS
    if (width, height) != _SERVER_OUTPUT_RESOLUTION:
        return False
    return video.get("codec_name") in _SERVER_VIDEO_CODECS


def pick_server_cdg_background(
    custom_dir: str | None = None, exclude: str | None = None
) -> CdgBackground | None:
    """Pick a background safe to composite into the server-side CDG encode.

    The first probed item that qualifies, trying `exclude` (shown last) only if
    nothing else does. None leaves the song as plain pixel-scaled CDG.
    """
    directory = cdg_background_dir(custom_dir)
    choices = media_choices(directory)
    ordered = [c for c in choices if c.name != exclude]
    ordered += [c for c in choices if c.name == exclude]
    for choice in ordered:
        if _is_server_compositable(os.path.join(directory, choice.name), choice.kind):
            return choice
    return None
