"""Playback control routes: which widen to a singer's own turn, which stay the admin's.

The gate each relaxed route runs is the one predicate; one owner/non-owner/admin
pass per route confirms it is wired, since the action itself is unchanged.
"""

from unittest.mock import MagicMock, patch

import pytest
from flask import Flask
from flask_babel import Babel

from pikaraoke.routes.controller import controller_bp
from tests.conftest import StubAdminAuth

# The singer of the song playing now, and of the one cued to start.
PLAYING_USER = "Alice"
CUED_USER = "Bob"
STRANGER = "Someone Else"


def _client(admin: bool = False, cookie: str | None = None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["ADMIN_AUTH"] = StubAdminAuth(admin)
    Babel(app)
    app.register_blueprint(controller_bp)
    # refuse() redirects a page caller here; the /api refusals never reach it.
    app.add_url_rule("/", "home.home", lambda: "")
    client = app.test_client()
    if cookie is not None:
        client.set_cookie("user", cookie)
    return client


def _karaoke():
    k = MagicMock()
    k.playback_controller.now_playing_user = PLAYING_USER
    k.playback_controller.is_paused = False
    k.queue_manager.queue = [
        {"file": "/songs/a.mp4", "user": CUED_USER, "title": "A", "semitones": 0}
    ]
    return k


class TestPlayWidensToTheCuedSinger:
    """Start belongs to the waiting turn's own singer, so the cued song's user passes."""

    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_the_cued_songs_singer_starts_it(self, get_instance):
        get_instance.return_value = k = _karaoke()
        response = _client(cookie=CUED_USER).post("/api/play")
        assert response.status_code == 200
        k.playback_controller.request_start.assert_called_once_with()

    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_another_guest_is_refused(self, get_instance):
        get_instance.return_value = k = _karaoke()
        response = _client(cookie=STRANGER).post("/api/play")
        assert response.status_code == 403
        k.playback_controller.request_start.assert_not_called()

    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_the_admin_starts_any_turn(self, get_instance):
        get_instance.return_value = k = _karaoke()
        response = _client(admin=True).post("/api/play")
        assert response.status_code == 200
        k.playback_controller.request_start.assert_called_once_with()


@patch("pikaraoke.routes.controller.broadcast_event")
class TestPlayingControlsWidenToThePlayingSinger:
    """Pause, restart and transpose belong to the playing turn's own singer."""

    @pytest.mark.parametrize(
        "path,method",
        [
            ("/api/pause", "pause"),
            ("/api/restart", "restart"),
            ("/api/transpose/3", "transpose_current"),
        ],
    )
    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_the_playing_singer_controls_their_song(self, get_instance, _broadcast, path, method):
        get_instance.return_value = k = _karaoke()
        response = _client(cookie=PLAYING_USER).post(path)
        assert response.status_code == 200

    @pytest.mark.parametrize("path", ["/api/pause", "/api/restart", "/api/transpose/3"])
    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_another_guest_is_refused(self, get_instance, _broadcast, path):
        get_instance.return_value = _karaoke()
        response = _client(cookie=STRANGER).post(path)
        assert response.status_code == 403

    @pytest.mark.parametrize("path", ["/api/pause", "/api/restart", "/api/transpose/3"])
    @patch("pikaraoke.routes.controller.get_karaoke_instance")
    def test_the_admin_controls_any_song(self, get_instance, _broadcast, path):
        get_instance.return_value = _karaoke()
        response = _client(admin=True).post(path)
        assert response.status_code == 200
