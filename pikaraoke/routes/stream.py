"""Video streaming routes for transcoded media playback."""

import os
import re
import time

import flask_babel
from flask import (
    Response,
    abort,
    make_response,
    request,
    send_file,
    send_from_directory,
)
from flask_smorest import Blueprint

_ = flask_babel.gettext

from pikaraoke.lib.auth import public
from pikaraoke.lib.background_video import cdg_background_dir
from pikaraoke.lib.current_app import get_karaoke_instance
from pikaraoke.lib.file_resolver import FileResolver, get_tmp_dir

stream_bp = Blueprint("stream", __name__)


def _is_passive() -> bool:
    """Whether this stream fetch must not count as the song starting.

    A phone watching along fetches the same stream as the TV. Without this it
    would trip start_song() - skewing position tracking and the master election -
    just by loading faster than the splash. A passive fetch serves bytes only.
    """
    return bool(request.args.get("passive"))


# Serves HLS playlist file - explicit .m3u8 extension
@stream_bp.route("/stream/<id>.m3u8")
@public
def stream_playlist(id):
    """Serve HLS playlist file."""
    file_path = os.path.join(get_tmp_dir(), f"{id}.m3u8")
    k = get_karaoke_instance()

    if not _is_passive():
        k.playback_controller.start_song(id)

    # Wait for playlist file to exist
    max_wait = 50  # 5 seconds max
    wait_count = 0
    while not os.path.exists(file_path) and wait_count < max_wait:
        time.sleep(0.1)
        wait_count += 1

    if os.path.exists(file_path):
        # Read file content and return with no-cache headers
        # This is critical for iOS Safari which aggressively caches playlists
        with open(file_path, "r") as f:
            content = f.read()
        response = make_response(content)
        response.headers["Content-Type"] = "application/vnd.apple.mpegurl"
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response
    else:
        return Response("Playlist not found", status=404)


# Serves HLS segment files - .m4s (fragmented MP4) extension
@stream_bp.route("/stream/<filename>.m4s")
@public
def stream_segment_m4s(filename):
    """Serve HLS segment file (fragmented MP4)."""
    # Security: prevent directory traversal
    if ".." in filename or "/" in filename:
        return Response("Invalid segment", status=400)

    segment_path = os.path.join(get_tmp_dir(), f"{filename}.m4s")

    if os.path.exists(segment_path):
        return send_file(segment_path, mimetype="video/mp4")
    else:
        return Response(f"Segment not found: {filename}.m4s", status=404)


# Serves init.mp4 header file for fMP4 (with unique filenames per stream)
@stream_bp.route("/stream/<filename>_init.mp4")
@public
def stream_init(filename):
    """Serve init.mp4 header file for fragmented MP4 streams."""
    # Security: prevent directory traversal
    if ".." in filename or "/" in filename:
        return Response("Invalid init file", status=400)

    init_path = os.path.join(get_tmp_dir(), f"{filename}_init.mp4")
    if os.path.exists(init_path):
        return send_file(init_path, mimetype="video/mp4")
    else:
        return Response("Init file not found", status=404)


# Legacy .ts support for backward compatibility
@stream_bp.route("/stream/<filename>.ts")
@public
def stream_segment(filename):
    """Serve HLS segment file (MPEG-TS)."""
    # Security: prevent directory traversal
    if ".." in filename or "/" in filename:
        return Response("Invalid segment", status=400)

    segment_path = os.path.join(get_tmp_dir(), f"{filename}.ts")

    if os.path.exists(segment_path):
        return send_file(segment_path, mimetype="video/mp2t")
    else:
        return Response(f"Segment not found: {filename}.ts", status=404)


# Main streaming route - serves HLS or progressive MP4 based on file extension
@stream_bp.route("/stream/<id>")
@public
def stream_main(id):
    """Route streaming request to HLS or progressive MP4."""
    # Check if it's an HLS request (.m3u8) or MP4 request (.mp4)
    if request.path.endswith(".m3u8"):
        return stream_playlist(id.replace(".m3u8", ""))
    elif request.path.endswith(".mp4"):
        return stream_progressive_mp4(id.replace(".mp4", ""))
    else:
        # Fallback: try HLS first
        return stream_playlist(id)


# Progressive MP4 streaming with init.mp4 + segments concatenation
# This method works with HLS-generated fMP4 segments but serves them as continuous MP4
# Compatible with Chrome, Firefox and RPi with hardware acceleration
@stream_bp.route("/stream/<id>.mp4")
@public
def stream_progressive_mp4(id):
    """Stream progressive MP4 from HLS-generated segments."""
    file_path = os.path.join(get_tmp_dir(), f"{id}.mp4")
    k = get_karaoke_instance()

    if not _is_passive():
        k.playback_controller.start_song(id)

    # Wait for output file to exist
    max_wait = 50  # 5 seconds max
    wait_count = 0
    while not os.path.exists(file_path) and wait_count < max_wait:
        time.sleep(0.1)
        wait_count += 1

    if not os.path.exists(file_path):
        return Response("Stream file not ready", status=404)

    def generate():
        position = 0  # Initialize the position variable
        chunk_size = 10240 * 1000 * 25  # Read file in up to 25MB chunks
        with open(file_path, "rb") as file:
            # None means transcoding finished or never started: stop and flush
            # the rest of the file. Snapshotting avoids a None.poll() race when
            # the process is cleared mid-stream.
            process = k.playback_controller.ffmpeg_process
            while process is not None and process.poll() is None:
                file.seek(position)  # Move to the last read position
                chunk = file.read(chunk_size)
                if chunk is not None and len(chunk) > 0:
                    yield chunk
                    position += len(chunk)  # Update the position with the size of the chunk
                time.sleep(1)  # Wait a bit before checking the file size again
                process = k.playback_controller.ffmpeg_process
            chunk = file.read(chunk_size)  # Read the last chunk
            yield chunk
            position += len(chunk)  # Update the position with the size of the chunk

    return Response(generate(), mimetype="video/mp4")


def _parse_byte_range(range_header: str, file_size: int) -> tuple[int, int] | None:
    """Resolve a single HTTP byte range to an inclusive (start, end), or None.

    Handles "bytes=N-M", the open "bytes=N-" and the suffix "bytes=-S" (the last
    S bytes). None means unparseable or unsatisfiable, which the caller answers
    with 416 rather than crashing on the old regex's missing match.
    """
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if match is None:
        return None
    start_str, end_str = match.groups()
    if start_str:
        start = int(start_str)
        end = int(end_str) if end_str else file_size - 1
    elif end_str:
        start = max(file_size - int(end_str), 0)
        end = file_size - 1
    else:
        return None
    end = min(end, file_size - 1)
    if start > end or start >= file_size:
        return None
    return start, end


def stream_file_path_full(file_path):
    try:
        file_size = os.path.getsize(file_path)
        range_header = request.headers.get("Range", None)
        if not range_header:
            with open(file_path, "rb") as file:
                file_content = file.read()
            return Response(file_content, mimetype="video/mp4")
        byte_range = _parse_byte_range(range_header, file_size)
        if byte_range is None:
            return Response(
                "Requested Range Not Satisfiable",
                status=416,
                headers={"Content-Range": f"bytes */{file_size}"},
            )
        start, end = byte_range
        with open(file_path, "rb") as file:
            file.seek(start)
            data = file.read(end - start + 1)
        headers = {
            "Content-Type": "video/mp4",
            "Accept-Ranges": "bytes",
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(len(data)),
        }
        return Response(data, status=206, headers=headers)
    except IOError:
        return Response("File not found.", status=404)


# Streams the file in full with proper range headers
# (Safari compatible, but requires the ffmpeg transcoding to be complete to know file size)
@stream_bp.route("/stream/full/<id>")
@public
def stream_full(id):
    """Stream video with range headers (Safari compatible)."""
    k = get_karaoke_instance()

    if not _is_passive():
        k.playback_controller.start_song(id)

    file_path = os.path.join(get_tmp_dir(), f"{id}.mp4")
    return stream_file_path_full(file_path)


@stream_bp.route("/stream/bg_video/<file>")
@public
def stream_bg_video(file):
    """Serve one background video by name.

    send_from_directory, not send_file: `file` comes from the URL, and only
    this refuses one that escapes the directory. No mimetype, so the extension
    decides and a .webm is not announced as mp4.
    """
    k = get_karaoke_instance()
    path = k.bg_video_path
    if path is None or not os.path.exists(path):
        abort(404)
    directory = path
    if os.path.isfile(path):
        # Pointing at one video is not consent to share the rest of its folder.
        if file != os.path.basename(path):
            abort(404)
        directory = os.path.dirname(path)
    return send_from_directory(directory, file)


@stream_bp.route("/stream/cdg_bg_media/<file>")
@public
def stream_cdg_bg_media(file):
    """Serve one CDG background item by name, from the room's folder or the set.

    send_from_directory, as for bg_video: `file` is from the URL, so only this
    refuses one that escapes the directory, and the extension sets the type - so
    an image is served with its own image/* mimetype.
    """
    k = get_karaoke_instance()
    return send_from_directory(cdg_background_dir(k.cdg_bg_media_path), file)


# subtitle .ass
@stream_bp.route("/subtitle/<id>")
@public
def stream_subtitle(id):
    """Serve subtitle file for the current song."""
    k = get_karaoke_instance()
    try:
        original_file_path = k.playback_controller.now_playing_filename
        now_playing_url = k.playback_controller.now_playing_url
        if original_file_path and now_playing_url and id in now_playing_url:
            fr = FileResolver(original_file_path)
            ass_file_path = fr.ass_file_path
            if ass_file_path and os.path.exists(ass_file_path):
                return send_file(
                    os.path.abspath(ass_file_path),
                    mimetype="text/plain",
                    as_attachment=False,
                    download_name=os.path.basename(ass_file_path),
                )
    except Exception as e:
        k.log_and_send(_("Failed to stream subtitle: ") + str(e), "danger")
        return Response("Subtitle streaming error.", status=500)
    return Response("Subtitle file not found for this stream ID.", status=404)
