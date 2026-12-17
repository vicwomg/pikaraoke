"""The home page renders the right controls for the admin and for a guest.

Ownership of the focus song is decided in the browser, so the server render only
settles admin-or-not: a guest's page carries the owner controls (shown by JS on
their own turn) but never Skip, volume or the mic, which stay the admin's.
"""

from unittest.mock import MagicMock, patch

import pytest

from pikaraoke.routes.home import home_bp
from tests.conftest import make_route_app

_LINKED = [("/api/now_playing", "now_playing.now_playing")]

# Markup unique to each control, by the id or label the template gives it.
START = 'id="start-song"'
PLAYING_KEY = 'id="transpose"'
PENDING_KEY = 'id="pending-transpose"'
PLAYING_SKIP = 'id="skip"'
PENDING_SKIP = 'id="pending-skip"'
VOLUME = 'id="volume-slider"'
MIC = "Microphones"

OWNER_CONTROLS = [START, PLAYING_KEY, PENDING_KEY]
ADMIN_ONLY = [PLAYING_SKIP, PENDING_SKIP, VOLUME, MIC]


def _render(admin: bool) -> str:
    app = make_route_app(home_bp, _LINKED, admin=admin)
    app.config["SITE_NAME"] = "PiKaraoke"
    k = MagicMock()
    k.is_transpose_enabled = True
    k.volume = 0.85
    k.sound_manager.available = True
    k.enable_phone_video = False
    k.song_manager.songs = []
    k.playback_controller.now_playing_transpose = 0
    with patch("pikaraoke.routes.home.get_karaoke_instance", return_value=k):
        return app.test_client().get("/").get_data(as_text=True)


@pytest.fixture(scope="module")
def guest_page():
    return _render(admin=False)


@pytest.fixture(scope="module")
def admin_page():
    return _render(admin=True)


@pytest.mark.parametrize("control", OWNER_CONTROLS)
def test_a_guest_page_carries_the_owner_controls(guest_page, control):
    assert control in guest_page


@pytest.mark.parametrize("control", ADMIN_ONLY)
def test_a_guest_page_withholds_the_admins_controls(guest_page, control):
    assert control not in guest_page


@pytest.mark.parametrize("control", OWNER_CONTROLS + ADMIN_ONLY)
def test_the_admin_page_carries_every_control(admin_page, control):
    assert control in admin_page
