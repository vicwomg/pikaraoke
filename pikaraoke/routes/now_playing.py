"""Now playing status endpoint."""

import logging
from threading import Lock

from flask import jsonify, request
from flask_smorest import Blueprint

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import broadcast_event, current_singer_name, get_karaoke_instance

nowplaying_bp = Blueprint("now_playing", __name__)

_ratings: dict[str, dict[str, dict]] = {}
_ratings_lock = Lock()


@nowplaying_bp.route("/api/now_playing")
@public
def now_playing():
    """Get current playback status."""
    k = get_karaoke_instance()
    try:
        return jsonify(k.get_now_playing())
    except Exception as e:
        logging.error("Problem loading /nowplaying, pikaraoke may still be starting up: " + str(e))
        return ""


@nowplaying_bp.route("/api/ratings/<playback_id>", methods=["GET", "POST"])
@public
def playback_ratings(playback_id: str):
    """Collect and summarize audience ratings for the currently playing song."""
    k = get_karaoke_instance()
    if playback_id != k.playback_controller.playback_id:
        return jsonify({"error": "This song is no longer playing"}), 409
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        user = current_singer_name()
        comment = str(data.get("comment", "")).strip()[:240]
        try:
            score = int(data.get("score"))
        except (TypeError, ValueError):
            return jsonify({"error": "A score from 1 to 100 is required"}), 400
        if not user or not 1 <= score <= 100:
            return jsonify({"error": "Join and choose a score from 1 to 100"}), 400
        with _ratings_lock:
            votes = _ratings.setdefault(playback_id, {})
            votes[user.casefold()] = {"user": user, "score": score, "comment": comment}
            while len(_ratings) > 100:
                _ratings.pop(next(iter(_ratings)))
            count = len(votes)
        broadcast_event("audience_ratings", {"playback_id": playback_id, "count": count})
        return jsonify({"success": True})
    with _ratings_lock:
        votes = list(_ratings.get(playback_id, {}).values())
    if not votes:
        return jsonify({"count": 0, "score": None, "comments": [], "votes": []})
    votes.sort(key=lambda vote: vote["user"].casefold())
    return jsonify({
        "count": len(votes),
        "score": round(sum(vote["score"] for vote in votes) / len(votes)),
        "comments": [vote["comment"] for vote in votes if vote["comment"]],
        "votes": votes,
    })
