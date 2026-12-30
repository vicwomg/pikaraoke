"""The authorization gate: every endpoint is decided, and refusals are uniform."""

import re

import pytest
from flask import Flask
from flask_babel import Babel

from pikaraoke.lib.auth import install_auth_gate, public
from tests.conftest import StubAdminAuth

# Every endpoint the room may reach. Opening a route to guests means editing
# this list, which is a line in a diff someone has to agree with.
EXPECTED_PUBLIC_ENDPOINTS = {
    "admin.auth",
    "admin.logout",
    "auth_api.auth_status",
    "auth_api.login",
    "bg_music.bg_music",
    "bg_music.bg_playlist",
    # Owner-or-admin playback controls: public to the gate, then each refuses a
    # caller who owns neither the playing nor the cued song.
    "controller.pause",
    "controller.play",
    "controller.restart",
    "controller.transpose",
    "files.browse",
    "home.home",
    "images.logo",
    "images.qrcode",
    "info.info",
    "now_playing.now_playing",
    "playlists.page",
    "playlist_api.index",
    "playlist_api.create",
    "playlist_api.detail",
    "playlist_api.rename",
    "playlist_api.delete",
    "playlist_api.add",
    "playlist_api.remove",
    "playlist_api.order",
    "playlist_api.share",
    "playlist_api.revoke",
    "playlist_api.queue",
    "playlist_api.preview",
    "playlist_api.append_matches",
    "queue.queue",
    "queue_api.delete_download_error",
    "queue_api.enqueue_form",
    "queue_api.get_current_downloads",
    "queue_api.get_queue",
    "queue_api.queue_pitch",
    "queue_api.retry_download_error",
    "search.search",
    "search_api.download",
    "sessions.history",
    "sessions.rankings",
    "sessions_api.get_plays",
    "settings.settings",
    "singers_api.login_singer",
    "singers_api.logout_singer",
    "singers_api.rename_singer",
    "singers_api.set_favourite",
    "singers_api.set_language",
    "singers_api.set_password",
    "singers_api.singer_status",
    "splash.get_score_phrases",
    "splash.splash",
    "stream.stream_bg_video",
    "stream.stream_cdg_bg_media",
    "stream.stream_full",
    "stream.stream_init",
    "stream.stream_playlist",
    "stream.stream_progressive_mp4",
    "stream.stream_segment_m4s",
    "stream.stream_subtitle",
}


def test_every_endpoint_is_decided(real_app):
    """Every route is public by explicit mark, or host-only. No third state."""
    marked = {
        rule.endpoint
        for rule in real_app.url_map.iter_rules()
        if getattr(real_app.view_functions[rule.endpoint], "pika_public", False)
    }
    assert marked == EXPECTED_PUBLIC_ENDPOINTS


def _gated_app(admin: bool):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["ADMIN_AUTH"] = StubAdminAuth(admin)
    Babel(app)
    app.add_url_rule("/", "home.home", public(lambda: "home"))
    app.add_url_rule("/open", "open", public(lambda: "open"))
    app.add_url_rule("/closed", "closed", lambda: "closed")
    app.add_url_rule("/api/closed", "api_closed", lambda: "closed")
    install_auth_gate(app)
    return app


class TestRefusal:
    """One shape for the whole app, chosen by what the caller is reading."""

    @pytest.fixture
    def guest(self):
        return _gated_app(admin=False).test_client()

    def test_an_unmarked_route_refuses_a_guest(self, guest):
        assert guest.get("/closed").status_code == 302

    def test_a_marked_route_answers_a_guest(self, guest):
        assert guest.get("/open").status_code == 200

    def test_the_admin_reaches_everything(self):
        client = _gated_app(admin=True).test_client()
        assert client.get("/closed").status_code == 200
        assert client.get("/api/closed").status_code == 200

    def test_an_api_path_refuses_in_json(self, guest):
        response = guest.get("/api/closed")
        assert response.status_code == 403
        assert response.get_json() == {"error": "Unauthorized"}

    def test_a_page_refusal_ignores_an_xhr_header(self, guest):
        """The path decides. A page is a page however the browser asked for it."""
        response = guest.get("/closed", headers={"X-Requested-With": "XMLHttpRequest"})
        assert response.status_code == 302

    def test_a_page_refusal_says_so(self, guest):
        """The redirect carries the reason, or it reads as a broken link."""
        guest.get("/closed")
        with guest.session_transaction() as session:
            assert "permission" in str(session["_flashes"])

    def test_an_unmatched_path_is_a_404_not_a_refusal(self, guest):
        assert guest.get("/nothing-here").status_code == 404


def _openapi_path(rule) -> str:
    """`/api/transpose/<semitones>` as the spec spells it."""
    return re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", rule.rule)


class TestSpec:
    """/apidocs answers what the gate answers, off the same markers."""

    @pytest.fixture
    def spec(self, real_app):
        return real_app.test_client().get("/openapi.json").get_json()

    def test_it_names_the_credential(self, spec):
        scheme = spec["components"]["securitySchemes"]["adminSession"]
        assert (scheme["type"], scheme["in"], scheme["name"]) == ("apiKey", "cookie", "session")

    def test_it_asks_for_the_credential_by_default(self, spec):
        assert spec["security"] == [{"adminSession": []}]

    def test_a_public_operation_clears_the_default(self, spec):
        assert spec["paths"]["/api/get_queue"]["get"]["security"] == []

    def test_a_host_only_operation_inherits_it(self, spec):
        assert "security" not in spec["paths"]["/api/skip"]["post"]

    def test_every_documented_operation_matches_its_marker(self, spec, real_app):
        for rule in real_app.url_map.iter_rules():
            operations = spec["paths"].get(_openapi_path(rule))
            if operations is None:
                continue
            is_public = getattr(real_app.view_functions[rule.endpoint], "pika_public", False)
            for method in rule.methods & {"GET", "POST", "PUT", "PATCH", "DELETE"}:
                security = operations[method.lower()].get("security")
                assert (security == []) is is_public, f"{method} {rule.rule}"
