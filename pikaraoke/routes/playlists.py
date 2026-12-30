"""Playlist pages and API. Public to the host gate, protected by singer sessions."""

import random
import sqlite3

import flask_babel
from flask import g, jsonify, render_template, request
from flask_smorest import Blueprint
from marshmallow import Schema, fields, validate

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import (
    broadcast_event,
    current_singer_id,
    current_singer_name,
    get_karaoke_instance,
    get_site_name,
)
from pikaraoke.lib.playlist_manager import PlaylistManager
from pikaraoke.lib.youtube_dl import canonical_youtube_url, get_youtube_id_from_url

playlists_bp = Blueprint("playlists", __name__)
playlist_api = Blueprint("playlist_api", __name__, url_prefix="/api/playlists")
_ = flask_babel.gettext


@playlists_bp.route("/playlists")
@public
def page():
    return render_template("playlists.html", site_title=get_site_name(), title=_("Playlists"))


class Name(Schema):
    name = fields.String(required=True, validate=validate.Length(min=1, max=100))


class Video(Schema):
    video_id = fields.String(required=True, validate=validate.Regexp(r"^[a-zA-Z0-9_-]{11}\Z"))
    title = fields.String(required=True, validate=validate.Length(min=1, max=500))


class Track(Schema):
    path = fields.String(required=True, validate=validate.Length(min=1))


class Order(Schema):
    songs = fields.List(fields.Integer(strict=True), required=True)
    previous = fields.List(fields.Integer(strict=True), required=True)


class Queue(Schema):
    shuffle = fields.Boolean(load_default=False)
    entry_id = fields.Integer(strict=True, validate=validate.Range(min=1))


def _error(message, status=400):
    return jsonify(error=message), status


def _changed(**values):
    # Send no names, paths or private playlist IDs to other devices.
    broadcast_event("playlists_changed")
    return jsonify(success=True, **values)


@playlist_api.before_request
def authorize():
    k = get_karaoke_instance()
    singer_id = current_singer_id()
    name = current_singer_name()
    singer = k.singer_manager.find(name) if name and singer_id else None
    if not singer or singer["id"] != singer_id or k.singer_manager.merged_into_name(name):
        return _error(_("Log in to a password-protected singer profile to use playlists."), 401)
    g.playlists = PlaylistManager(k.db)
    g.singer = singer
    raw_id = (request.view_args or {}).get("pid")
    if raw_id is not None:
        if raw_id > 2**63 - 1:
            return _error(_("Playlist not found"), 404)
        g.playlist = g.playlists.get_playlist(raw_id, singer_id)
        if not g.playlist:
            return _error(_("Playlist not found"), 404)


@playlist_api.after_request
def no_cache(response):
    response.cache_control.no_store = True
    return response


@playlist_api.route("", methods=["GET"])
@public
def index():
    """Lists owned by this singer."""
    return jsonify(playlists=g.playlists.get_playlists(g.singer["id"]), singer=g.singer["name"])


@playlist_api.route("", methods=["POST"])
@public
@playlist_api.arguments(Name)
def create(data):
    """Create a personal playlist."""
    try:
        pid = g.playlists.create_playlist(g.singer["id"], data["name"])
    except ValueError as exc:
        return _error(str(exc))
    except sqlite3.IntegrityError:
        return _error(_("A playlist with this name already exists."), 409)
    return _changed(id=pid), 201


@playlist_api.route("/<int:pid>")
@public
def detail(pid):
    """Resolve the current file or download state for each entry."""
    k = get_karaoke_instance()
    songs = g.playlists.get_songs(pid, g.singer["id"])
    if songs is None:
        return _error(_("Playlist not found"), 404)
    states = k.download_manager.video_states()
    for song in songs:
        path = song.pop("file_path")
        if path and path in k.song_manager.songs:
            song.update(label=k.song_manager.display_name_from_path(path), status="ready")
        elif song["youtube_id"]:
            song["status"] = states.get(canonical_youtube_url(song["youtube_id"]), "offline")
        else:
            song.update(label=song["label"] or _("Missing file"), status="missing")
    return jsonify(playlist=g.playlist, songs=songs)


@playlist_api.route("/<int:pid>", methods=["PATCH"])
@public
@playlist_api.arguments(Name)
def rename(data, pid):
    """Rename an owned playlist."""
    try:
        if not g.playlists.rename_playlist(pid, g.singer["id"], data["name"]):
            return _error(_("Playlist not found"), 404)
    except ValueError as exc:
        return _error(str(exc))
    except sqlite3.IntegrityError:
        return _error(_("A playlist with this name already exists."), 409)
    return _changed()


@playlist_api.route("/<int:pid>", methods=["DELETE"])
@public
def delete(pid):
    """Delete a list without deleting library files."""
    if not g.playlists.delete_playlist(pid, g.singer["id"]):
        return _error(_("Playlist not found"), 404)
    return _changed()


@playlist_api.route("/<int:pid>/songs", methods=["POST"])
@public
@playlist_api.arguments(Track)
def add(data, pid):
    """Add an existing library track without queuing it."""
    track_id, _youtube = get_karaoke_instance().db.get_song_identity(data["path"])
    if not track_id:
        return _error(_("Song is not in the library"), 404)
    if not g.playlists.add_song(pid, g.singer["id"], track_id):
        return _error(_("Song already added or unavailable."), 409)
    return _changed()


@playlist_api.route("/<int:pid>/songs/<int:track>", methods=["DELETE"])
@public
def remove(pid, track):
    """Remove one playlist entry."""
    if track > 2**63 - 1 or not g.playlists.remove_song(pid, g.singer["id"], track):
        return _error(_("Song not found"), 404)
    return _changed()


@playlist_api.route("/<int:pid>/order", methods=["PUT"])
@public
@playlist_api.arguments(Order)
def order(data, pid):
    """Move songs only if nobody changed the sequence in the meantime."""
    try:
        ok = g.playlists.reorder_songs(
            pid, g.singer["id"], data["songs"], previous=data["previous"]
        )
    except ValueError as exc:
        return _error(str(exc), 409)
    return _changed() if ok else _error(_("Cannot edit this playlist."), 403)


def _download(video_id, title):
    k = get_karaoke_instance()
    url = canonical_youtube_url(video_id)
    if not url or get_youtube_id_from_url(url) != video_id:
        return _error(_("Invalid video ID"))
    path = k.db.get_paths_by_youtube_ids([video_id]).get(video_id)
    if path and path in k.song_manager.songs:
        return _changed(status="ready")
    state = k.download_manager.video_states().get(url)
    if state not in ("pending", "downloading"):
        k.download_manager.queue_download(url, False, g.singer["name"], title)
        state = "pending"
    return _changed(status=state)


@playlist_api.route("/<int:pid>/videos", methods=["POST"])
@public
@playlist_api.arguments(Video)
def video(data, pid):
    """Remember the selection immediately, without adding to the playback queue."""
    title = data["title"].strip() or data["video_id"]
    if not g.playlists.add_video(pid, g.singer["id"], data["video_id"], title):
        return _error(_("Song already in this playlist."), 409)
    return _download(data["video_id"], title)


@playlist_api.route("/<int:pid>/songs/<int:track>/download", methods=["POST"])
@public
def retry(pid, track):
    """Retry an unavailable entry using only the video ID saved by its owner."""
    rows = g.playlists.get_songs(pid, g.singer["id"]) or []
    row = next((r for r in rows if r["entry_id"] == track), None)
    if not row or not row["youtube_id"]:
        return _error(_("Download not found"), 404)
    return _download(row["youtube_id"], row["label"])


@playlist_api.route("/<int:pid>/queue", methods=["POST"])
@public
@playlist_api.arguments(Queue)
def queue(data, pid):
    """Submit a copy of the selection through the regular queue rules."""
    k = get_karaoke_instance()
    entries = g.playlists.get_songs(pid, g.singer["id"])
    if entries is None:
        return _error(_("Playlist not found"), 404)
    if "entry_id" in data:
        entries = [row for row in entries if row["entry_id"] == data["entry_id"]]
        if not entries:
            return _error(_("Song not found"), 404)
    if data["shuffle"]:
        random.shuffle(entries)
    user = g.singer["name"]
    available = k.song_manager.songs
    added = 0
    reason = ""
    for row in entries:
        path = row["file_path"]
        if not path or path not in available:
            reason = _("Song is not in the library")
            continue
        key = k.singer_manager.get_saved_key(user, path)
        ok, message = k.queue_manager.enqueue(path, user, semitones=key)
        if ok:
            added += 1
        else:
            reason = message
    return jsonify(added=added, skipped=len(entries) - added, reason=reason)
