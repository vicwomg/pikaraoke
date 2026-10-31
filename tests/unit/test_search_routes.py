"""Tests for the Add New page: it acquires songs and flags ones already held."""

import json
import subprocess
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask
from flask_babel import Babel

from pikaraoke.lib.singer_manager import SINGER_NAME_MAX_LENGTH
from pikaraoke.lib.youtube_dl import SearchResult
from pikaraoke.routes.search import search_bp
from pikaraoke.routes.search_api import search_api_bp
from tests.conftest import make_route_app

HELD = SearchResult("Held Song", "https://youtu.be/aaaaaaaaaaa", "aaaaaaaaaaa", "Chan", "3:21")
MISSING = SearchResult(
    "Missing Song", "https://youtu.be/zzzzzzzzzzz", "zzzzzzzzzzz", "Chan", "4:05"
)

# The rendered elements, not the bare class name -- that also appears in the page's CSS.
# The row carries the queue-or-not intent, so there is no global toggle to read.
QUEUE_BUTTON = 'class="button is-success search_result_items_download" data-queue="1"'
SAVE_BUTTON = 'class="button search_result_items_download" data-queue=""'


@pytest.fixture
def app():
    return make_route_app(
        search_bp,
        [
            ("/", "home.home"),
            ("/queue", "queue.queue"),
            ("/browse", "files.browse"),
            ("/info", "info.info"),
            ("/api/download", "search_api.download"),
            ("/api/preview", "search_api.preview"),
            ("/upload", "upload.upload_page"),
        ],
    )


def _rows(response):
    """The rendered result rows only.

    The page's script block builds the in-library markup client-side for songs
    that finish downloading, so a whole-body search matches text that is not on
    screen.
    """
    body = response.data.decode()
    start = body.index('<ul id="search-results"')
    return body[start : body.index("</ul>", start)]


def _search(client, results, library_matches):
    k = MagicMock()
    k.db.get_paths_by_youtube_ids.return_value = library_matches
    with (
        patch("pikaraoke.routes.search.get_karaoke_instance", return_value=k),
        patch("pikaraoke.routes.search.get_site_name", return_value="PiKaraoke"),
        patch("pikaraoke.routes.search.get_search_results", return_value=results),
    ):
        return client.get("/search?search_string=whatever"), k


class TestAcquisitionOnly:
    def test_page_renders_without_the_local_library_dropdown(self, client):
        response, _ = _search(client, [MISSING], {})
        body = response.data.decode()
        assert response.status_code == 200
        assert "selectize" not in body
        # The removed dropdown was the only element naming this field; the shared
        # queueing script in base.html posts it, so the bare name now matches that.
        assert 'id="song_to_add"' not in body
        assert "search_string_input" in body

    def test_autocomplete_endpoint_is_gone(self, client):
        assert client.get("/autocomplete?q=abba").status_code == 404


class TestYtdlBrokenAlert:
    """A failed search raises ytdl.broken and keeps the page rendering."""

    def _search_raising(self, client, exc, reachable=True):
        k = MagicMock()
        with (
            patch("pikaraoke.routes.search.get_karaoke_instance", return_value=k),
            patch("pikaraoke.routes.search.get_site_name", return_value="PiKaraoke"),
            patch("pikaraoke.routes.search.get_search_results", side_effect=exc),
            patch("pikaraoke.routes.search.is_youtube_reachable", return_value=reachable),
        ):
            return client.get("/search?search_string=abba"), k

    def test_search_failure_raises_the_alert_and_renders_the_form(self, client):
        response, k = self._search_raising(client, subprocess.CalledProcessError(1, "yt-dlp"))
        assert response.status_code == 200
        assert "search_string_input" in response.data.decode()
        raised = [c.args for c in k.events.emit.call_args_list if c.args[0] == "alert"]
        assert raised and raised[0][1] == "ytdl.broken"
        assert raised[0][2] == "danger"

    def test_missing_binary_is_caught_too(self, client):
        _, k = self._search_raising(client, FileNotFoundError("no yt-dlp"))
        assert any(
            c.args[0] == "alert" and c.args[1] == "ytdl.broken"
            for c in k.events.emit.call_args_list
        )

    def test_corrupt_binary_oserror_is_caught(self, client):
        # A replaced/garbage binary raises a bare OSError (e.g. WinError 193),
        # which must still surface as the alert rather than a 500.
        _, k = self._search_raising(client, OSError(8, "Exec format error"))
        assert any(
            c.args[0] == "alert" and c.args[1] == "ytdl.broken"
            for c in k.events.emit.call_args_list
        )

    def test_unparseable_output_is_caught_too(self, client):
        # yt-dlp exits clean but emits non-JSON: must raise the alert, not 500.
        _, k = self._search_raising(client, json.JSONDecodeError("bad", "", 0))
        assert any(
            c.args[0] == "alert" and c.args[1] == "ytdl.broken"
            for c in k.events.emit.call_args_list
        )

    def test_offline_does_not_raise_the_alert(self, client):
        _, k = self._search_raising(
            client, subprocess.CalledProcessError(1, "yt-dlp"), reachable=False
        )
        assert not any(
            c.args[0] == "alert" and c.args[1] == "ytdl.broken"
            for c in k.events.emit.call_args_list
        )

    def test_successful_search_clears_the_alert(self, client):
        _, k = _search(client, [MISSING], {})
        assert ("alert_clear", "ytdl.broken") in [c.args for c in k.events.emit.call_args_list]


class TestLibraryMatches:
    def test_looked_up_once_for_the_whole_page(self, client):
        _, k = _search(client, [HELD, MISSING], {})
        k.db.get_paths_by_youtube_ids.assert_called_once_with(["aaaaaaaaaaa", "zzzzzzzzzzz"])

    def test_not_queried_when_there_are_no_results(self, client):
        with (
            patch("pikaraoke.routes.search.get_karaoke_instance") as get_k,
            patch("pikaraoke.routes.search.get_site_name", return_value="PiKaraoke"),
        ):
            client.get("/search")
            get_k.return_value.db.get_paths_by_youtube_ids.assert_not_called()

    def test_held_song_offers_a_queue_action_instead_of_a_download(self, client):
        response, _ = _search(client, [HELD], {"aaaaaaaaaaa": "/songs/Held Song.mp4"})
        rows = _rows(response)
        assert "In library" in rows
        assert "add-song-link" in rows
        assert QUEUE_BUTTON not in rows
        assert SAVE_BUTTON not in rows

    def test_missing_song_offers_both_queue_and_save(self, client):
        """The row carries the intent, so there is no global queue-once-downloaded toggle."""
        response, _ = _search(client, [MISSING], {})
        rows = _rows(response)
        assert "In library" not in rows
        assert QUEUE_BUTTON in rows
        assert SAVE_BUTTON in rows

    def test_no_global_queue_toggle_remains(self, client):
        """The removed checkboxes were #add-to-queue-direct and #add-to-queue-search."""
        response, _ = _search(client, [MISSING], {})
        assert "add-to-queue" not in response.data.decode()

    def test_a_mixed_page_renders_both(self, client):
        response, _ = _search(client, [HELD, MISSING], {"aaaaaaaaaaa": "/songs/Held Song.mp4"})
        rows = _rows(response)
        assert "In library" in rows
        assert "add-song-link" in rows
        assert QUEUE_BUTTON in rows
        assert SAVE_BUTTON in rows

    def test_every_result_field_reaches_the_row(self, client):
        """The download script reads value= and data-ytTitle, so a dropped field
        breaks downloading at click time on a page that still looks correct."""
        response, _ = _search(client, [MISSING], {})
        rows = _rows(response)
        assert 'data-ytTitle="Missing Song"' in rows
        assert 'value="https://youtu.be/zzzzzzzzzzz"' in rows
        assert "vi/zzzzzzzzzzz/mqdefault.jpg" in rows
        assert "4:05" in rows
        assert "Chan" in rows


class TestDownloadRequiresName:
    """A download must carry a name, the same invariant as the queue add: the
    song is attributed the moment it is requested."""

    @pytest.fixture
    def api_client(self):
        app = Flask(__name__)
        Babel(app)
        app.register_blueprint(search_api_bp)
        return app.test_client()

    def _download(self, client, body):
        return client.post("/api/download", data=json.dumps(body), content_type="application/json")

    @pytest.mark.parametrize("name", ["", "   ", "\t"])
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_blank_name_refused(self, mock_get_instance, api_client, name):
        body = {
            "song_url": "https://youtu.be/dQw4w9WgXcQ",
            "song_title": "T",
            "song_added_by": name,
        }

        assert self._download(api_client, body).status_code == 422
        # Validation refuses before the view runs, so no download is queued.
        mock_get_instance.assert_not_called()

    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_absent_name_refused(self, mock_get_instance, api_client):
        body = {"song_url": "https://youtu.be/dQw4w9WgXcQ", "song_title": "T"}

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_name",
        [
            '<img src=x onerror="console.log(document.domain)">',
            "Alice <script>",
            "Bob > Carol",
            "x" * (SINGER_NAME_MAX_LENGTH + 1),
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_angle_brackets_or_overlong_name_refused(self, mock_get_instance, api_client, bad_name):
        body = {
            "song_url": "https://youtu.be/dQw4w9WgXcQ",
            "song_title": "T",
            "song_added_by": bad_name,
        }

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_url",
        [
            "--batch-file=/etc/hostname",
            "--config-locations=/etc/passwd",
            "http://127.0.0.1:8080/internal",
            "https://evil.com/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/watch?v=short",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_non_youtube_or_option_song_url_refused_on_download(
        self, mock_get_instance, api_client, bad_url
    ):
        body = {"song_url": bad_url, "song_title": "T", "song_added_by": "Tester"}

        assert self._download(api_client, body).status_code == 422
        mock_get_instance.assert_not_called()

    @pytest.mark.parametrize(
        "bad_url",
        [
            "--batch-file=/etc/hostname",
            "http://127.0.0.1:8080/internal",
            "https://evil.com/watch?v=dQw4w9WgXcQ",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_stream_url")
    def test_non_youtube_or_option_url_refused_on_preview(
        self, mock_get_stream_url, api_client, bad_url
    ):
        assert api_client.get(f"/api/preview?url={bad_url}").status_code == 422
        mock_get_stream_url.assert_not_called()

    @pytest.mark.parametrize(
        "input_url",
        [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ?si=abc",
            "https://www.youtube.com/v/dQw4w9WgXcQ",
            "dQw4w9WgXcQ",
        ],
    )
    @patch("pikaraoke.routes.search_api.get_karaoke_instance")
    def test_valid_youtube_url_or_id_canonicalized_on_download(
        self, mock_get_instance, api_client, input_url
    ):
        body = {"song_url": input_url, "song_title": "T", "song_added_by": "Tester"}

        resp = self._download(api_client, body)
        assert resp.status_code == 200
        mock_get_instance.return_value.download_manager.queue_download.assert_called_once_with(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ", False, "Tester", "T"
        )
