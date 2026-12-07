"""API for previewing and downloading YouTube results."""

import flask_babel
from flask import jsonify
from flask_smorest import Blueprint
from marshmallow import Schema, ValidationError, fields, validate, validates_schema

from pikaraoke.lib.auth import public
from pikaraoke.lib.current_app import broadcast_event, get_karaoke_instance
from pikaraoke.lib.singer_manager import SINGER_NAME_MAX_LENGTH
from pikaraoke.lib.youtube_dl import (
    canonical_youtube_url,
    download_youtube_subtitle,
    get_stream_url,
    get_video_metadata,
    get_youtube_id_from_url,
)

_ = flask_babel.gettext
_SUBTITLE_LANGUAGE_CHOICES = ("", "en", "zh-Hant", "zh-Hans", "ja", "ko", "es", "fr")

search_api_bp = Blueprint("search_api", __name__)


def _validate_youtube_target(value: str, field_name: str) -> str:
    canonical = canonical_youtube_url(value)
    if canonical is None:
        # MSG: Error when a download or preview URL is not a valid YouTube video URL or ID
        raise ValidationError(_("Invalid YouTube URL"), field_name)
    return canonical


class PreviewQuery(Schema):
    url = fields.String(required=True, metadata={"description": "YouTube video URL to preview"})
    quality = fields.Integer(
        load_default=1080, validate=validate.OneOf((2160, 1440, 1080, 720, 480, 360))
    )

    @validates_schema
    def check_url(self, data, **kwargs):
        data["url"] = _validate_youtube_target(data["url"], "url")


class DownloadBody(Schema):
    song_url = fields.String(required=True, metadata={"description": "YouTube URL to download"})
    song_added_by = fields.String(
        required=True,
        validate=validate.Length(max=SINGER_NAME_MAX_LENGTH),
        metadata={"description": "Name of the user requesting the download"},
    )
    song_title = fields.String(
        required=True, metadata={"description": "Display title for the song"}
    )
    queue = fields.Boolean(
        load_default=False, metadata={"description": "Whether to queue the song after download"}
    )
    quality = fields.Integer(
        load_default=1080, validate=validate.OneOf((2160, 1440, 1080, 720, 480, 360))
    )
    subtitle_language = fields.String(
        load_default="", validate=validate.OneOf(_SUBTITLE_LANGUAGE_CHOICES)
    )

    @validates_schema
    def check_fields(self, data, **kwargs):
        name = data["song_added_by"]
        # Whitespace-only is blank: it would be truthy everywhere the name is read.
        if not name.strip():
            # MSG: Error when a download is requested without a name
            raise ValidationError(_("A name is required"), "song_added_by")
        if "<" in name or ">" in name:
            # MSG: Error when a singer name contains disallowed HTML angle brackets
            raise ValidationError(_("Invalid singer name"), "song_added_by")
        data["song_url"] = _validate_youtube_target(data["song_url"], "song_url")


class StreamEnqueueBody(Schema):
    song_url = fields.String(required=True)
    song_added_by = fields.String(
        required=True,
        validate=validate.Length(max=SINGER_NAME_MAX_LENGTH),
    )
    song_title = fields.String(load_default="")
    duration = fields.Integer(load_default=None, allow_none=True, validate=validate.Range(min=1))
    quality = fields.Integer(load_default=1080, validate=validate.OneOf((2160, 1440, 1080, 720, 480, 360)))
    subtitle_language = fields.String(
        load_default="", validate=validate.OneOf(_SUBTITLE_LANGUAGE_CHOICES)
    )

    @validates_schema
    def check_fields(self, data, **kwargs):
        name = data["song_added_by"]
        if not name.strip() or "<" in name or ">" in name:
            raise ValidationError(_("Invalid singer name"), "song_added_by")
        data["song_added_by"] = name.strip()
        data["song_url"] = _validate_youtube_target(data["song_url"], "song_url")


@search_api_bp.route("/api/preview")
@public
@search_api_bp.arguments(PreviewQuery, location="query")
def preview(query):
    """Get a direct stream URL for previewing a YouTube video."""
    stream_url = get_stream_url(query["url"], query["quality"])
    if stream_url is None:
        return jsonify({"error": "Could not fetch stream URL"}), 500
    return jsonify({"stream_url": stream_url})


@search_api_bp.route("/api/download", methods=["POST"])
@public
@search_api_bp.arguments(DownloadBody, location="json")
def download(form):
    """Download a video from YouTube."""
    k = get_karaoke_instance()
    song = form["song_url"]
    user = form["song_added_by"]
    title = form["song_title"]
    queue = form.get("queue", False)

    # Queue the download (processed serially by the download worker)
    k.download_manager.queue_download(
        song,
        queue,
        user,
        title,
        max_height=form["quality"],
        subtitle_language=form["subtitle_language"] or None,
    )

    return jsonify({"status": "ok"})


@search_api_bp.route("/api/stream/enqueue", methods=["POST"])
@public
@search_api_bp.arguments(StreamEnqueueBody, location="json")
def enqueue_stream(form):
    """Queue a YouTube source URL for playback without downloading it."""
    k = get_karaoke_instance()
    url = form["song_url"]
    title = form["song_title"]
    duration = form["duration"]
    metadata = get_video_metadata(url) if not title or duration is None else None
    title = title or (metadata and metadata["title"]) or url
    duration = duration or (metadata and metadata["duration"])
    youtube_id = (metadata and metadata["youtube_id"]) or get_youtube_id_from_url(url)
    survivor = k.singer_manager.merged_into_name(form["song_added_by"])
    if survivor:
        return jsonify({"success": False, "error": _("This name was merged into %(name)s", name=survivor)}), 400

    subtitle_path = None
    if form["subtitle_language"]:
        subtitle_path = download_youtube_subtitle(
            url,
            k.download_path,
            form["subtitle_language"],
            k.youtubedl_proxy,
            k.additional_ytdl_args,
        )

    result = k.queue_manager.enqueue(
        url,
        form["song_added_by"],
        source_url=url,
        title=title,
        duration=duration,
        youtube_id=youtube_id,
        source_quality=form["quality"],
        subtitle_path=subtitle_path,
    )
    if result[0]:
        broadcast_event("queue_update")
    return jsonify({"success": bool(result[0]), "message": result[1]})
