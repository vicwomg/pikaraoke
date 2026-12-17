"""is_song_owner: the one predicate every relaxed playback control shares.

A turn is the admin's or its own singer's, and nobody else's. The name is matched
the normalized, case-insensitive way the singers table keys names.
"""

import pytest
from flask import Flask

from pikaraoke.lib.current_app import is_song_owner
from tests.conftest import StubAdminAuth


def _app(admin: bool) -> Flask:
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["ADMIN_AUTH"] = StubAdminAuth(admin)
    return app


def _owns(song_user, cookie=None, admin=False):
    headers = {"Cookie": f"user={cookie}"} if cookie is not None else {}
    with _app(admin).test_request_context("/", headers=headers):
        return is_song_owner(song_user)


class TestOwnership:
    def test_the_named_singer_owns_their_song(self):
        assert _owns("Alice", cookie="Alice") is True

    def test_a_casing_difference_still_matches(self):
        assert _owns("Alice", cookie="alice") is True

    def test_surrounding_whitespace_is_ignored(self):
        # js-cookie percent-encodes, so a padded name arrives encoded.
        assert _owns("Alice", cookie="%20Alice%20") is True

    def test_another_singer_does_not_own_it(self):
        assert _owns("Alice", cookie="Bob") is False

    def test_a_nameless_device_owns_nothing(self):
        assert _owns("Alice", cookie=None) is False


class TestAdminAndEmptyState:
    def test_the_admin_owns_every_turn(self):
        assert _owns("Alice", cookie=None, admin=True) is True

    def test_the_admin_owns_even_when_nothing_is_cued(self):
        assert _owns(None, cookie=None, admin=True) is True

    @pytest.mark.parametrize("song_user", [None, ""])
    def test_no_song_is_never_a_match_for_a_guest(self, song_user):
        # Nothing playing or queued must miss, not throw.
        assert _owns(song_user, cookie="Alice") is False
