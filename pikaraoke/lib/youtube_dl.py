from __future__ import annotations

import json
import logging
import os
import re
import shlex
import subprocess
import sys
from glob import glob
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from pikaraoke.lib.get_platform import get_installed_js_runtime
from pikaraoke.lib.ytdlp_binary import ensure_ytdlp_binary, ytdlp_command

# YouTube video IDs are always exactly 11 characters
YOUTUBE_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{11}")


@dataclass
class SearchResult:
    """One YouTube search hit. Channel and duration may be empty."""

    title: str
    url: str
    video_id: str
    channel: str
    duration: str  # formatted M:SS, not seconds


def _js_runtime_args() -> list[str]:
    """Return yt-dlp args to select the preferred JS runtime, if any."""
    runtime = get_installed_js_runtime()
    if runtime and runtime != "deno":
        # Deno is automatically assumed by yt-dlp, and does not need specification here
        return ["--js-runtimes", runtime]
    return []


def get_youtubedl_version() -> str:
    """Get the installed yt-dlp version.

    Returns:
        Version string of the installed yt-dlp or an error message.
    """
    try:
        cmd = ytdlp_command() + ["--version"]
        return subprocess.check_output(cmd).strip().decode("utf8")
    except (subprocess.CalledProcessError, FileNotFoundError, PermissionError) as e:
        logging.warning(f"Could not get yt-dlp version: {e}")
        return "Not found"
    except Exception as e:
        logging.error(f"Unexpected error getting yt-dlp version: {e}")
        return "Error"


def get_youtube_id_from_url(url: str) -> str | None:
    """Extract the YouTube video ID from a URL.

    Supports youtube.com/watch?v=, m.youtube.com/?v=, youtube.com/v/,
    youtube.com/shorts/, and youtu.be/ formats.

    The ID is validated against the canonical 11-character shape so tracking
    params (&pp=, &t=, &si=) can never leak into the ID and silently break
    lookups of the downloaded file.

    Args:
        url: YouTube video URL.

    Returns:
        The video ID string, or None if parsing failed.
    """
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host == "youtu.be" or host.endswith(".youtu.be"):
        video_id = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com") or host.endswith(
        (".youtube.com", ".youtube-nocookie.com")
    ):
        video_id = parse_qs(parsed.query).get("v", [""])[0]
        if not video_id:
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2 and parts[0] in ("v", "shorts", "embed", "live"):
                video_id = parts[1]

    if not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        logging.error(f"Error parsing youtube id from url: {url}")
        return None
    return video_id


def canonical_youtube_url(url_or_id: str) -> str | None:
    """Validate a YouTube URL or 11-char video ID and return the canonical watch URL.

    Returns:
        Canonical 'https://www.youtube.com/watch?v=<id>' URL, or None if invalid.
    """
    if YOUTUBE_ID_PATTERN.fullmatch(url_or_id):
        video_id = url_or_id
    else:
        video_id = get_youtube_id_from_url(url_or_id)
    if video_id is None:
        return None
    return f"https://www.youtube.com/watch?v={video_id}"


def upgrade_youtubedl() -> str:
    """Upgrade yt-dlp to the latest version.

    Acquires the self-updating standalone binary when this platform has one, so
    the upgrade survives a uv.lock re-sync. Then runs the binary's own `-U`
    self-update, falling back to pip only when running from the pinned module.

    Returns:
        The new version string after upgrade.
    """
    binary, downloaded = ensure_ytdlp_binary()

    if binary is not None and downloaded:
        # The binary was just fetched at the latest release, so it is already
        # current. Running `-U` now would be a redundant network check that
        # logs a confusing "already up to date" right after the install.
        version = get_youtubedl_version()
        logging.info(f"Installed yt-dlp {version} at {binary}")
        return version

    try:
        output = (
            subprocess.check_output(ytdlp_command() + ["-U"], stderr=subprocess.STDOUT)
            .decode("utf8")
            .strip()
        )
        logging.debug(output)
    except subprocess.CalledProcessError as e:
        output = e.output.decode("utf8")
        # The standalone binary self-updates in place, so a non-zero exit is a
        # genuine failure. The module always exits non-zero to point at pip, so
        # there its error output is expected and parsed below.
        if binary is not None:
            logging.error(f"yt-dlp self-update failed: {output.strip()}")
            return get_youtubedl_version()
    except (FileNotFoundError, PermissionError) as e:
        logging.warning(f"Could not run yt-dlp for upgrade: {e}")
        return get_youtubedl_version()

    if "is up to date" in output.lower():
        version = get_youtubedl_version()
        source = "binary" if binary is not None else "module"
        logging.info(f"yt-dlp {source} is already up to date (version {version})")
        return version

    if binary is not None:
        # `-U` on the standalone binary already downloaded and replaced itself.
        version = get_youtubedl_version()
        logging.info(f"Upgraded yt-dlp binary to version {version}")
        return version

    # Pinned module: `-U` cannot replace a pip install, so it reports back to pip.
    upgrade_success = False
    if "pip" in output.lower():
        pip_cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"]

        # Outside a venv, pip requires --break-system-packages on modern Python
        if sys.prefix == sys.base_prefix:
            pip_cmd.append("--break-system-packages")

        try:
            logging.info(f"yt-dlp is outdated! Attempting upgrade via {pip_cmd}...")
            subprocess.check_output(pip_cmd, stderr=subprocess.STDOUT)
            upgrade_success = True
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            logging.error(f"Failed to upgrade yt-dlp using pip: {e}")

    youtubedl_version = get_youtubedl_version()
    if upgrade_success:
        logging.info(f"Done. Installed version: {youtubedl_version}")
    else:
        logging.error(f"Failed to upgrade yt-dlp. Current version: {youtubedl_version}")
    return youtubedl_version


# Prefixes on the lines the templates below produce, read back by DownloadManager.
PROGRESS_PREFIX = "[pk]|"
POSTPROCESS_PREFIX = "[pk-post]|"
SIZE_PREFIX = "[pk-size]|"
PATH_PREFIX = "[pk-path]|"

# Pipe-delimited: speed and ETA render as "Unknown B/s" when yt-dlp has no estimate, so
# whitespace splitting breaks exactly when the download is struggling.
_DOWNLOAD_PROGRESS_TEMPLATE = (
    f"download:{PROGRESS_PREFIX}%(progress._percent_str)s|%(progress._speed_str)s"
    "|%(progress._eta_str)s|%(info.vcodec)s"
)
_POSTPROCESS_PROGRESS_TEMPLATE = f"postprocess:{POSTPROCESS_PREFIX}%(progress.postprocessor)s"
# Both formats' sizes, emitted once before the first byte.
_SIZE_PRINT_TEMPLATE = f"before_dl:{SIZE_PREFIX}%(requested_formats.:.filesize,filesize_approx)s"
# after_move fires past the merge, so it names the final playable file, not a fragment.
_PATH_PRINT_TEMPLATE = f"after_move:{PATH_PREFIX}%(filepath)s"
SUPPORTED_VIDEO_HEIGHTS = (2160, 1440, 1080, 720, 480, 360)
SUBTITLE_LANGUAGES = {
    "en": "^en$",
    "zh-Hant": "^zh-Hant$",
    "zh-Hans": "^zh-Hans$",
    "ja": "^ja$",
    "ko": "^ko$",
    "es": "^es$",
    "fr": "^fr$",
}


def build_ytdl_download_command(
    video_url: str,
    download_path: str,
    high_quality: bool = False,
    youtubedl_proxy: str | None = None,
    additional_args: str | None = None,
    max_height: int | None = None,
    subtitle_language: str | None = None,
) -> list[str]:
    """Build the yt-dlp command line for downloading a video.

    Args:
        video_url: URL of the video to download.
        download_path: Directory path where videos will be saved.
        high_quality: If True, cap the download at 1080p; otherwise cap it at 720p.
        youtubedl_proxy: Optional proxy server URL.
        additional_args: Optional additional command-line arguments as a string.

    Returns:
        List of command-line arguments for subprocess execution.
    """
    dl_path = os.path.join(download_path, "%(title)s---%(id)s.%(ext)s")
    # AV1 ships in an mp4 container, so ext!=webm admits it and -S only sorts. Filtering
    # on the codec is what keeps playback a stream copy instead of a libx264 transcode.
    # Both branches must be DASH: "mp4" selects the best pre-merged format, and YouTube
    # refuses those far more often than it refuses the separate streams.
    height = max_height or (1080 if high_quality else 720)
    # The capped fallback matters because -S sorts on resolution: without it, a video with
    # no avc1 DASH pair lands on a 1080p HLS variant no matter what the cap says.
    # Every fallback needs acodec!=none: a video-only format otherwise satisfies
    # best[...], downloads, exits 0, then fails at -map 0:a -- a "successful"
    # download that cannot play. The bare +bestaudio pair covers opus-in-webm-only.
    file_quality = (
        f"bestvideo[vcodec^=avc1][height<={height}]+bestaudio[ext!=webm]"
        f"/bestvideo[vcodec^=avc1][height<={height}]+bestaudio"
        f"/best[ext!=webm][height<={height}][acodec!=none]"
        "/best[ext!=webm][acodec!=none]"
    )
    args = [
        "-f",
        file_quality,
        "--newline",
        "--progress-template",
        _DOWNLOAD_PROGRESS_TEMPLATE,
        "--progress-template",
        _POSTPROCESS_PROGRESS_TEMPLATE,
        "--print",
        _SIZE_PRINT_TEMPLATE,
        "--print",
        _PATH_PRINT_TEMPLATE,
        # --print implies --quiet, which would silence the progress lines above.
        "--no-quiet",
        "-o",
        dl_path,
        "-S",
        "vcodec:h264",
        "--compat-options",
        "filename-sanitization",
    ]
    cmd = ytdlp_command() + args + _js_runtime_args()
    if youtubedl_proxy:
        cmd += ["--proxy", youtubedl_proxy]
    if additional_args:
        cmd += shlex.split(additional_args)
    if subtitle_language in SUBTITLE_LANGUAGES:
        cmd += [
            "--ignore-errors",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            SUBTITLE_LANGUAGES[subtitle_language],
            "--sub-format",
            "vtt",
        ]
    cmd += ["--", video_url]
    return cmd


def _matching_vtt_files(download_path: str, video_id: str) -> list[str]:
    """Find yt-dlp VTT sidecars belonging to one YouTube video."""
    return glob(os.path.join(download_path, f"*---{video_id}*.vtt"))


def find_youtube_subtitle(
    video_path: str, video_id: str | None = None, language: str | None = None
) -> str | None:
    """Find a VTT sidecar matching a downloaded video's basename and language."""
    video_id = video_id or get_youtube_id_from_url(os.path.basename(video_path))
    if not video_id:
        return None
    base, _ = os.path.splitext(video_path)
    exact_match = base + ".vtt"
    sidecars = glob(base + ".*.vtt")
    if language:
        language_pattern = SUBTITLE_LANGUAGES.get(language)
        preferred = [
            path
            for path in sidecars
            if language_pattern
            and re.match(
                language_pattern,
                os.path.basename(path).rsplit(f"---{video_id}", 1)[-1].lstrip(".").rsplit(".", 1)[0],
                re.IGNORECASE,
            )
        ]
        if not preferred:
            return exact_match if os.path.isfile(exact_match) else None
        sidecars = preferred
    return sidecars[0] if sidecars else (exact_match if os.path.isfile(exact_match) else None)


def download_youtube_subtitle(
    video_url: str,
    download_path: str,
    language: str,
    proxy: str | None = None,
    additional_args: str | None = None,
) -> str | None:
    """Download one selected YouTube subtitle language without downloading media."""
    canonical_url = canonical_youtube_url(video_url)
    language_pattern = SUBTITLE_LANGUAGES.get(language)
    video_id = get_youtube_id_from_url(canonical_url) if canonical_url else None
    if not canonical_url or not video_id or not language_pattern:
        return None

    os.makedirs(download_path, exist_ok=True)
    output_template = os.path.join(download_path, "%(title)s---%(id)s.%(ext)s")
    cmd = ytdlp_command() + [
        "--ignore-errors",
        "--skip-download",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs",
        language_pattern,
        "--sub-format",
        "vtt",
        "--compat-options",
        "filename-sanitization",
        "-o",
        output_template,
    ]
    cmd += _js_runtime_args()
    if proxy:
        cmd += ["--proxy", proxy]
    if additional_args:
        cmd += shlex.split(additional_args)
    cmd += ["--", canonical_url]

    try:
        result = subprocess.run(cmd, capture_output=True, timeout=45)
    except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError) as e:
        logging.warning("Could not download %s subtitle for %s: %s", language, canonical_url, e)
        return None
    if result.returncode != 0:
        logging.info("No %s subtitle downloaded for %s", language, canonical_url)
        return None

    matches = _matching_vtt_files(download_path, video_id)
    if not matches:
        return None
    # Match the requested suffix (including regional variants) rather than returning
    # a stale sidecar left by an earlier request for another language.
    preferred = [
        path
        for path in matches
        if re.match(
            language_pattern,
            os.path.basename(path).rsplit(f"---{video_id}", 1)[-1].lstrip(".").rsplit(".", 1)[0],
            re.IGNORECASE,
        )
    ]
    if not preferred:
        exact_matches = [path for path in matches if path.endswith(f"---{video_id}.vtt")]
        return exact_matches[0] if exact_matches else None
    return preferred[0]


def get_search_results(query: str) -> list[SearchResult]:
    """Search YouTube for videos matching the query.

    Args:
        query: Search query string, passed to YouTube verbatim. Quoting is the
            caller's, and reaches YouTube as part of the query text.

    Returns:
        One SearchResult per hit, in the order yt-dlp reported them.
    """
    logging.info(f"Searching YouTube for: {query}")
    num_results = 10
    yt_search = f"ytsearch{num_results}:{query}"
    cmd = ytdlp_command() + ["-j", "--no-playlist", "--flat-playlist", yt_search]
    logging.debug(f"yt-dlp search command: {' '.join(cmd)}")
    try:
        output = subprocess.check_output(cmd).decode("utf-8", "ignore")
        logging.debug(f"Search results: {output}")
        results = []
        for line in output.split("\n"):
            if len(line) <= 2:
                continue
            j = json.loads(line)
            if "title" not in j or "url" not in j:
                continue
            channel = j.get("channel") or j.get("uploader") or ""
            duration_raw = j.get("duration")
            duration_str = ""
            if isinstance(duration_raw, (int, float)):
                seconds = int(duration_raw)
                duration_str = f"{seconds // 60}:{seconds % 60:02d}"
            results.append(SearchResult(j["title"], j["url"], j["id"], channel, duration_str))
        return results
    except subprocess.CalledProcessError as e:
        logging.debug(f"Error while executing search: {e}")
        raise


def get_video_metadata(video_url: str) -> dict[str, str | int | None] | None:
    """Read a YouTube video's title and duration without downloading media."""
    canonical_url = canonical_youtube_url(video_url)
    if canonical_url is None:
        return None
    cmd = ytdlp_command() + ["--dump-single-json", "--no-warnings", "--no-playlist"]
    cmd += _js_runtime_args()
    cmd += ["--", canonical_url]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=20)
        if result.returncode != 0:
            logging.warning("yt-dlp metadata lookup failed for %s", canonical_url)
            return None
        data = json.loads(result.stdout.decode("utf-8"))
        return {
            "title": str(data.get("title") or "").strip(),
            "duration": int(data["duration"]) if data.get("duration") else None,
            "youtube_id": str(data.get("id") or ""),
        }
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError) as e:
        logging.warning("Could not read YouTube metadata for %s: %s", canonical_url, e)
        return None


# yt-dlp reports HLS variants as ext=mp4 even though their URL is an .m3u8 playlist
# that only Safari can play, so protocol=https is what keeps the preview progressive.
# The SABR rollout is session-dependent, so even a good client is occasionally refused,
# and a <video> element gets one attempt at a bad URL.
_PREVIEW_ATTEMPTS = 3
_VERIFY_TIMEOUT_SECONDS = 5
_STREAM_CLIENTS = ("android", "web", "ios")


def _resolve_stream_url(video_url: str, max_height: int, client: str = "android") -> str | None:
    """Ask yt-dlp for a progressive stream URL. No guarantee it will serve bytes."""
    # Prefer a combined audio/video format the browser can play without a local download.
    # Some sources only offer progressive formats below the requested cap, so yt-dlp
    # selects the best compatible stream at or below it.
    format_selector = (
        f"best[ext=mp4][protocol=https][vcodec!=none][acodec!=none][height<={max_height}]"
        f"/best[protocol=https][vcodec!=none][acodec!=none][height<={max_height}]"
    )
    cmd = ytdlp_command() + [
        "-g",
        "-f",
        format_selector,
        "--extractor-args",
        f"youtube:player_client={client}",
    ]
    cmd += _js_runtime_args()
    cmd += ["--", video_url]
    logging.debug(f"yt-dlp get stream URL command: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        if result.returncode != 0:
            logging.warning(
                f"yt-dlp stream URL failed for {video_url}: {result.stderr.decode('utf-8', 'ignore')}"
            )
            return None
        output = result.stdout.decode("utf-8").strip()
        if not output:
            logging.warning(f"yt-dlp returned empty output for: {video_url}")
            return None
        stream_url = output.splitlines()[0]
        # Available formats vary between calls, so a manifest can still slip through.
        if ".m3u8" in stream_url or "/manifest/" in stream_url:
            logging.warning(f"yt-dlp returned a manifest, not a stream, for: {video_url}")
            return None
        return stream_url
    except subprocess.TimeoutExpired:
        logging.error(f"yt-dlp stream URL timed out for: {video_url}")
        return None
    except (FileNotFoundError, PermissionError) as e:
        logging.error(f"Could not run yt-dlp: {e}")
        return None


def _serves_bytes(stream_url: str) -> bool:
    """Check the stream answers a browser, asking for one block so nothing downloads."""
    # Lazy so importing this module never pulls requests in ahead of gevent's patching.
    import requests

    try:
        response = requests.get(
            stream_url,
            headers={"Range": "bytes=0-1023"},
            timeout=_VERIFY_TIMEOUT_SECONDS,
            stream=True,
        )
        response.close()
        return response.status_code in (200, 206)
    except requests.RequestException as e:
        logging.warning(f"Preview stream check failed: {e}")
        return False


def get_stream_url(video_url: str, max_height: int = 1080) -> str | None:
    """Get a browser-playable stream URL for a YouTube video, without downloading it.

    Args:
        video_url: YouTube video URL or 11-character video ID.

    Returns:
        A stream URL confirmed to serve bytes, or None if invalid or every attempt was refused.
    """
    canonical_url = canonical_youtube_url(video_url)
    if canonical_url is None:
        return None
    if max_height not in SUPPORTED_VIDEO_HEIGHTS:
        max_height = 1080
    for attempt in range(_PREVIEW_ATTEMPTS):
        client = _STREAM_CLIENTS[attempt % len(_STREAM_CLIENTS)]
        stream_url = _resolve_stream_url(canonical_url, max_height, client)
        if stream_url is None:
            logging.info(
                "Could not resolve preview stream for %s (attempt %d/%d)",
                canonical_url,
                attempt + 1,
                _PREVIEW_ATTEMPTS,
            )
            continue
        if _serves_bytes(stream_url):
            return stream_url
        logging.info(
            f"Preview stream refused for {canonical_url}, re-resolving "
            f"(attempt {attempt + 1}/{_PREVIEW_ATTEMPTS})"
        )
    return None
