"""Playback control routes for skip, pause, volume, and transpose."""

import logging
import os
import re
from glob import glob

import requests
from opencc import OpenCC
from flask import current_app, jsonify, request
from flask_smorest import Blueprint

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import broadcast_event, get_karaoke_instance
from pikaraoke.lib.metadata_parser import regex_tidy

controller_bp = Blueprint("controller", __name__)
_TRADITIONAL_CHINESE = OpenCC("s2t")
_CAPTION_EXTENSIONS = {".ass", ".ssa", ".srt", ".vtt", ".lrc", ".ttml", ".sub", ".smi", ".scc"}


def _has_caption(song_path: str) -> bool:
    stem = os.path.splitext(song_path)[0]
    return any(
        os.path.isfile(path) and os.path.splitext(path)[1].casefold() in _CAPTION_EXTENSIONS
        for path in glob(stem + ".*")
    )


@controller_bp.route("/api/skip", methods=["POST"])
def skip():
    """Skip the playing song, or drop the song cued to start when autoplay is off."""
    k = get_karaoke_instance()
    # Fade the splash video only when one is playing; a cued song has no player to stop.
    if k.playback_controller.is_playing:
        broadcast_event("skip", "user command")
    k.skip()
    return jsonify({"success": True})


@controller_bp.route("/api/pause", methods=["POST"])
@public
def pause():
    """Toggle pause/resume playback."""
    k = get_karaoke_instance()
    if k.playback_controller.is_paused:
        broadcast_event("play")
    else:
        broadcast_event("pause")
    k.playback_controller.pause()
    return jsonify({"success": True})


@controller_bp.route("/api/play", methods=["POST"])
def play():
    """Start the song waiting on the splash when autoplay is off.

    No socket broadcast: the run loop pops the song and the now_playing update
    carries the player into playback.
    """
    k = get_karaoke_instance()
    k.playback_controller.request_start()
    return jsonify({"success": True})


@controller_bp.route("/api/transpose/<semitones>", methods=["POST"])
def transpose(semitones):
    """Transpose (pitch shift) the current song."""
    k = get_karaoke_instance()
    broadcast_event("skip", "transpose current")
    k.transpose_current(int(semitones))
    return jsonify({"success": True})


@controller_bp.route("/api/restart", methods=["POST"])
def restart():
    """Restart the current song, or re-cue it to wait when autoplay is off."""
    k = get_karaoke_instance()
    # Autoplay off re-cues to the waiting state (a skip-like stop); on replays in place.
    if k.preferences.get_or_default("autoplay"):
        broadcast_event("restart")
    else:
        broadcast_event("skip", "restart")
    k.restart()
    return jsonify({"success": True})


@controller_bp.route("/api/volume/<volume>", methods=["POST"])
@public
def volume(volume):
    """Set the playback volume."""
    k = get_karaoke_instance()
    broadcast_event("volume", volume)
    k.volume_change(float(volume))
    return jsonify({"success": True})


@controller_bp.route("/api/vol_up", methods=["POST"])
@public
def vol_up():
    """Increase volume by 10%."""
    k = get_karaoke_instance()
    broadcast_event("volume", "up")
    k.vol_up()
    return jsonify({"success": True})


@controller_bp.route("/api/vol_down", methods=["POST"])
@public
def vol_down():
    """Decrease volume by 10%."""
    k = get_karaoke_instance()
    broadcast_event("volume", "down")
    k.vol_down()
    return jsonify({"success": True})


@controller_bp.route("/api/sound/<effect>", methods=["POST"])
@public
def sound_effect(effect):
    """Play a short crowd sound on every connected splash display."""
    if effect not in {"applause", "cheer"}:
        return jsonify({"success": False}), 404
    broadcast_event("sound_effect", effect)
    return jsonify({"success": True})


@controller_bp.route("/api/subtitles", methods=["POST"])
@public
def subtitles():
    """Set splash subtitle visibility and line display mode."""
    data = request.get_json(silent=True) or {}
    enabled = data.get("enabled")
    mode = data.get("mode")
    if not isinstance(enabled, bool) or mode not in {"line", "three", "all"}:
        return jsonify({"success": False, "error": "Invalid subtitle settings"}), 400
    controller = get_karaoke_instance().playback_controller
    controller.subtitles_enabled = enabled
    controller.subtitle_mode = mode
    settings = {"enabled": enabled, "mode": mode}
    broadcast_event("subtitle_settings", settings)
    return jsonify({"success": True, **settings})


@controller_bp.route("/api/subtitle-offset", methods=["POST"])
@public
def subtitle_offset():
    data = request.get_json(silent=True) or {}
    try:
        offset = float(data["offset"]) if "offset" in data else None
        delta = float(data["delta"]) if "delta" in data else None
        if offset is None and delta is None:
            raise ValueError("missing offset")
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Invalid subtitle offset"}), 400
    controller = get_karaoke_instance().playback_controller
    controller.subtitle_offset = round(offset if offset is not None else controller.subtitle_offset + delta, 1)
    if controller.now_playing_filename:
        controller.database.set_metadata(
            f"subtitle_offset:{os.path.abspath(controller.now_playing_filename)}",
            str(controller.subtitle_offset),
        )
    # Publish the authoritative playback state as well as the lightweight event:
    # this keeps splash clients and home controls in sync on mobile browsers too.
    controller.events.emit("now_playing_update")
    broadcast_event("subtitle_offset", controller.subtitle_offset)
    return jsonify({"success": True, "offset": controller.subtitle_offset})


@controller_bp.route("/api/lyrics/search", methods=["POST"])
@public
def search_and_download_lyrics():
    """Find lyrics for the current song through LiriQo and save them beside it."""
    k = get_karaoke_instance()
    song_path = k.playback_controller.now_playing_filename
    data = request.get_json(silent=True) or {}
    if not song_path or not os.path.isfile(song_path):
        return jsonify({"success": False, "error": "目前沒有可搜尋的歌曲。"}), 400
    if data.get("filename") != os.path.basename(song_path):
        return jsonify({"success": False, "error": "歌曲已切換，請重新搜尋。"}), 409

    lyric_path = os.path.splitext(song_path)[0] + ".lrc"
    if _has_caption(song_path):
        return jsonify({"success": False, "error": "這首歌已有字幕或歌詞檔。", "exists": True}), 409

    stem = os.path.splitext(os.path.basename(song_path))[0]
    match = re.search(r"---([A-Za-z0-9_-]{11})$", stem)
    video_id = match.group(1) if match else None
    display_name = k.song_manager.display_name_from_path(song_path)
    # PiKaraoke filenames conventionally use "Artist - Title". LiriQo's
    # free-text query matches more reliably with the title before the artist.
    query_parts = re.split(r"\s+[-|｜]\s+", display_name, maxsplit=1)
    query = (f"{query_parts[1]} {query_parts[0]}" if len(query_parts) == 2 else display_name)
    requested_query = (data.get("query") or "").strip()
    if requested_query:
        params = {"Q": requested_query[:200]}
    elif video_id:
        params = {"v": video_id}
    else:
        return jsonify({"success": False, "error": "搜尋欄空白，且目前影片檔名沒有 YouTube Video ID。"}), 400
    headers = {
        "User-Agent": f"PiKaraoke/{current_app.config.get('API_VERSION', 'unknown')}",
        "X-Client-ID": "pikaraoke-liriqo-integration",
    }
    base_url = "https://api.liriqo-alfarrizi.my.id/v1"
    try:
        primary = {}
        selected_by_video_id = False
        for lookup_params in [params]:
            response = requests.get(f"{base_url}/lyrics", params=lookup_params, headers=headers, timeout=30)
            if not response.ok:
                raw_body = response.text
                logging.error(
                    "LiriQo HTTP error: status=%s params=%r response=%s",
                    response.status_code,
                    lookup_params,
                    raw_body,
                )
                return jsonify({
                    "success": False, "kind": "http_error",
                    "error": f"歌詞服務 HTTP 錯誤（{response.status_code}）：{raw_body[:1000]}",
                }), 502
            try:
                result = response.json()
            except ValueError:
                raw_body = response.text
                logging.error("LiriQo returned invalid JSON: status=%s response=%s", response.status_code, raw_body)
                return jsonify({"success": False, "kind": "api_error", "error": f"歌詞服務回傳無效資料：{raw_body[:1000]}"}), 502
            # LiriQo uses HTTP 200 plus count=0 and an explanatory `error`
            # string for an ordinary no-match. Treat that as a search miss,
            # allowing the video-ID lookup to fall back to the title query.
            if result.get("count") == 0 or (
                result.get("primary") is None and not result.get("error")
            ):
                logging.info(
                    "LiriQo found no lyrics: status=%s params=%r response=%s",
                    response.status_code,
                    lookup_params,
                    response.text,
                )
                continue
            if result.get("error"):
                raw_error = result.get("error")
                logging.error(
                    "LiriQo API error: status=%s params=%r response=%s",
                    response.status_code,
                    lookup_params,
                    response.text,
                )
                return jsonify({"success": False, "kind": "api_error", "error": f"歌詞服務錯誤：{raw_error}"}), 502
            primary = result.get("primary") or {}
            if primary and (primary.get("timed") or primary.get("plain")):
                params = lookup_params
                selected_by_video_id = "v" in lookup_params
                break
        if not primary or not (primary.get("timed") or primary.get("plain")):
            return jsonify({"success": False, "kind": "not_found", "not_found": True, "error": "找不到這首歌的歌詞。"}), 404

        logging.info(
            "LiriQo lyrics selected: provider=%s upstream=%s source=%s sync=%s title=%r artist=%r",
            primary.get("provider", "unknown"),
            primary.get("upstreamProvider", "unknown"),
            primary.get("lyricsSource", "unknown"),
            primary.get("syncLevel", "unknown"),
            (result.get("metadata") or {}).get("title"),
            (result.get("metadata") or {}).get("artist"),
        )

        if selected_by_video_id:
            lrc_response = requests.get(f"{base_url}/lrc", params=params, headers=headers, timeout=30)
        else:
            lrc_response = None
        if lrc_response is None or lrc_response.status_code == 404:
            lines = []
            for line in primary.get("timed") or []:
                seconds = max(0, float(line.get("start", 0)) / 1000)
                minutes, remainder = divmod(seconds, 60)
                lines.append(f"[{int(minutes):02d}:{remainder:05.2f}]{line.get('text', '')}")
            if not lines and primary.get("plain"):
                lines = primary["plain"].splitlines()
            lrc_content = "\n".join(lines)
        else:
            if not lrc_response.ok:
                logging.error("LiriQo LRC HTTP error: status=%s response=%s", lrc_response.status_code, lrc_response.text)
                return jsonify({"success": False, "kind": "http_error", "error": f"歌詞匯出失敗（HTTP {lrc_response.status_code}）：{lrc_response.text[:1000]}"}), 502
            lrc_content = lrc_response.content.decode("utf-8-sig")
        if not lrc_content.strip():
            return jsonify({"success": False, "kind": "not_found", "not_found": True, "error": "找到歌曲，但沒有可下載的同步歌詞。"}), 404
        with open(lyric_path, "x", encoding="utf-8-sig", newline="") as lyric_file:
            lyric_file.write(lrc_content)
        k.playback_controller.now_playing_subtitle_path = lyric_path
        k.playback_controller.events.emit("now_playing_update")
        return jsonify({"success": True, "filename": os.path.basename(lyric_path)})
    except FileExistsError:
        return jsonify({"success": False, "error": "這首歌已有歌詞檔。", "exists": True}), 409
    except requests.RequestException as exc:
        logging.exception("LiriQo connection/request failure: %s", exc)
        return jsonify({"success": False, "kind": "connection_error", "error": f"連線歌詞服務失敗：{exc}"}), 502


@controller_bp.route("/api/lyrics/convert-traditional", methods=["POST"])
@public
def convert_lyrics_to_traditional():
    """Convert only LRC lyric text, retaining timestamps and metadata tags."""
    k = get_karaoke_instance()
    song_path = k.playback_controller.now_playing_filename
    data = request.get_json(silent=True) or {}
    if not song_path or data.get("filename") != os.path.basename(song_path):
        return jsonify({"success": False, "error": "歌曲已切換，請重新操作。"}), 409
    lyric_path = os.path.splitext(song_path)[0] + ".lrc"
    if not os.path.isfile(lyric_path):
        return jsonify({"success": False, "error": "找不到這首歌的 LRC 歌詞檔。"}), 404
    with open(lyric_path, encoding="utf-8-sig") as lyric_file:
        original = lyric_file.read()
    timestamp = re.compile(r"(\[\d{1,3}:\d{2}(?:[.:]\d{1,3})?\])")
    converted_lines = []
    for line in original.splitlines():
        # Keep all bracket tags intact; convert only the text following time tags.
        tags = re.match(r"^(?:\[[^\]]+\])+", line)
        converted_lines.append(tags.group(0) + _TRADITIONAL_CHINESE.convert(line[tags.end():]) if tags else _TRADITIONAL_CHINESE.convert(line))
    with open(lyric_path, "w", encoding="utf-8-sig", newline="") as lyric_file:
        lyric_file.write("\n".join(converted_lines))
    k.playback_controller.events.emit("now_playing_update")
    return jsonify({"success": True, "filename": os.path.basename(lyric_path)})
