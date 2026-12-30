"""Playlist pages and API. Public to the host gate, protected by singer sessions."""

import csv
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
    get_admin_auth,
    get_karaoke_instance,
    get_site_name,
    is_admin,
)
from pikaraoke.lib.playlist_import import match_csv
from pikaraoke.lib.playlist_manager import PlaylistManager
from pikaraoke.lib.singer_manager import normalize_name

playlists_bp = Blueprint("playlists", __name__)
playlist_api = Blueprint("playlist_api", __name__, url_prefix="/api/playlists")
_ = flask_babel.gettext


@playlists_bp.route("/playlists")
@public
def page():
    return render_template("playlists.html", site_title=get_site_name(), title=_("Playlists"))


class Name(Schema):
    name = fields.String(required=True, validate=validate.Length(min=1, max=100))


class Member(Name):
    role = fields.String(required=True, validate=validate.OneOf(["viewer", "editor"]))


class Track(Schema):
    path = fields.String(required=True, validate=validate.Length(min=1))


class Order(Schema):
    songs = fields.List(fields.Integer(strict=True), required=True)
    previous = fields.List(fields.Integer(strict=True), required=True)


class Queue(Schema):
    shuffle = fields.Boolean(load_default=False)
    song_id = fields.Integer(strict=True, validate=validate.Range(min=1))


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
    # When no admin password is configured, is_admin() is true for every guest.
    moderate = get_admin_auth().is_password_set() and is_admin()
    g.playlists = PlaylistManager(k.db, moderator=moderate)
    g.singer = singer
    raw_id = (request.view_args or {}).get("pid")
    if raw_id is not None:
        if raw_id > 2**63 - 1:
            return _error(_("Playlist not found"), 404)
        g.playlist = g.playlists.get_playlist(raw_id, singer_id)
        if not g.playlist:
            return _error(_("Playlist not found"), 404)
        role = g.playlist["role"]
        if request.method in ("GET", "HEAD", "OPTIONS") or request.endpoint == "playlist_api.queue":
            return None
        if role in ("owner", "admin"):
            return None
        if role == "editor" and request.endpoint in {
            "playlist_api.add",
            "playlist_api.remove",
            "playlist_api.order",
            "playlist_api.preview",
            "playlist_api.append_matches",
        }:
            return None
        return _error(_("You cannot change this playlist."), 403)


@playlist_api.after_request
def no_cache(response):
    response.cache_control.no_store = True
    return response


@playlist_api.route("", methods=["GET"])
@public
def index():
    """Lists owned by or shared with this singer."""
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
    """Read a playlist, including membership for the owner."""
    sid = g.singer["id"]
    songs = g.playlists.get_songs(pid, sid)
    if songs is None:
        return _error(_("Playlist not found"), 404)
    library = get_karaoke_instance().song_manager
    for song in songs:
        song["label"] = library.display_name_from_path(song.pop("file_path"))
    return jsonify(playlist=g.playlist, songs=songs, members=g.playlists.members(pid, sid))


@playlist_api.route("/<int:pid>", methods=["PATCH"])
@public
@playlist_api.arguments(Name)
def rename(data, pid):
    """Rename as owner or moderator."""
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


@playlist_api.route("/<int:pid>/members", methods=["POST"])
@public
@playlist_api.arguments(Member)
def share(data, pid):
    """Grant or change access for a protected profile by name."""
    if not g.playlists.share(pid, g.singer["id"], normalize_name(data["name"]), data["role"]):
        return _error(_("Choose another singer who has set a password."), 400)
    return _changed()


@playlist_api.route("/<int:pid>/members/<int:member>", methods=["DELETE"])
@public
def revoke(pid, member):
    """Revoke access immediately."""
    if member > 2**63 - 1 or not g.playlists.unshare(pid, g.singer["id"], member):
        return _error(_("Member not found"), 404)
    return _changed()


@playlist_api.route("/<int:pid>/queue", methods=["POST"])
@public
@playlist_api.arguments(Queue)
def queue(data, pid):
    """Submit a copy of the selection through the regular queue rules."""
    k = get_karaoke_instance()
    entries = g.playlists.get_songs(pid, g.singer["id"])
    if entries is None:
        return _error(_("Playlist not found"), 404)
    if "song_id" in data:
        entries = [row for row in entries if row["song_id"] == data["song_id"]]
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
        if path not in available:
            reason = _("Song is not in the library")
            continue
        key = k.singer_manager.get_saved_key(user, path)
        ok, message = k.queue_manager.enqueue(path, user, semitones=key)
        if ok:
            added += 1
        else:
            reason = message
    return jsonify(added=added, skipped=len(entries) - added, reason=reason)


class Preview(Schema):
    text = fields.String(required=True, validate=validate.Length(max=1_000_000))


class Matches(Schema):
    songs = fields.List(
        fields.Integer(strict=True, validate=validate.Range(min=1, max=2**63 - 1)),
        required=True,
        validate=validate.Length(min=1, max=1000),
    )


@playlist_api.route("/<int:pid>/preview", methods=["POST"])
@public
@playlist_api.arguments(Preview)
def preview(data, pid):
    """Match track names and artists without changing the library or playlist."""
    k = get_karaoke_instance()
    rows = k.db.query("SELECT id, title, artist, file_path FROM songs")
    songs = (
        dict(row, label=k.song_manager.display_name_from_path(row["file_path"])) for row in rows
    )
    try:
        return jsonify(matches=match_csv(data["text"], songs))
    except (ValueError, csv.Error) as exc:
        return _error(str(exc))


@playlist_api.route("/<int:pid>/import", methods=["POST"])
@public
@playlist_api.arguments(Matches)
def append_matches(data, pid):
    """Import confirmed local tracks in playlist order."""
    added = g.playlists.add_songs(pid, g.singer["id"], data["songs"])
    return _changed(added=added, skipped=len(data["songs"]) - added)
