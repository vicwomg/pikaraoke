"""Playback control routes for skip, pause, volume, and transpose."""

from flask import jsonify, request
from flask_smorest import Blueprint

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import broadcast_event, get_karaoke_instance

controller_bp = Blueprint("controller", __name__)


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
    if k.playback_controller.now_playing_source_url:
        return jsonify({"success": False, "error": "Direct streams cannot be transposed"}), 409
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
