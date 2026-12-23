"""Tests for the background videos: which ones play, and what serves them."""

import json
import re
from unittest.mock import MagicMock, patch

import pytest

from pikaraoke.lib.background_video import (
    CdgBackground,
    cdg_background_dir,
    pick_cdg_background,
    pick_server_cdg_background,
    video_choices,
)
from pikaraoke.routes.splash import splash_bp
from pikaraoke.routes.stream import stream_bp
from tests.conftest import make_route_app

CANARY = "TOP-SECRET-CANARY"


@pytest.fixture
def video_dir(tmp_path):
    """A directory of background videos, with a canary file one level up."""
    videos = tmp_path / "videos"
    videos.mkdir()
    (videos / "one.mp4").write_text("first-video", encoding="utf-8")
    (videos / "two.webm").write_text("second-video", encoding="utf-8")
    (videos / "notes.txt").write_text("not a video", encoding="utf-8")
    (tmp_path / "secret.txt").write_text(CANARY, encoding="utf-8")
    return videos


class TestServingOneVideo:
    """The route named in the page, serving a video the URL asks for by name."""

    @pytest.fixture
    def app(self):
        return make_route_app(stream_bp, [])

    @pytest.fixture
    def karaoke(self):
        k = MagicMock()
        with patch("pikaraoke.routes.stream.get_karaoke_instance", return_value=k):
            yield k

    @pytest.mark.parametrize(
        "attempt",
        [
            "..%5Csecret.txt",
            "..\\secret.txt",
            "..%2Fsecret.txt",
            "..%5C..%5Csecret.txt",
            "C%3A%5CWindows%5Cwin.ini",
        ],
    )
    def test_refuses_a_path_outside_the_video_directory(self, client, karaoke, video_dir, attempt):
        """Flask's converter refuses a forward slash, but not a backslash or a
        drive letter, so on Windows these all resolved outside the directory."""
        karaoke.bg_video_path = str(video_dir)

        response = client.get(f"/stream/bg_video/{attempt}")

        assert response.status_code == 404
        assert CANARY not in response.get_data(as_text=True)

    def test_serves_a_video_from_the_directory(self, client, karaoke, video_dir):
        karaoke.bg_video_path = str(video_dir)

        response = client.get("/stream/bg_video/one.mp4")

        assert response.status_code == 200
        assert response.get_data(as_text=True) == "first-video"

    @pytest.mark.parametrize(
        ("video", "expected_type"),
        [("one.mp4", "video/mp4"), ("two.webm", "video/webm")],
    )
    def test_a_video_declares_its_own_type(self, client, karaoke, video_dir, video, expected_type):
        """A directory may hold mixed formats, and Safari believes the header."""
        karaoke.bg_video_path = str(video_dir)

        assert client.get(f"/stream/bg_video/{video}").mimetype == expected_type

    def test_a_neighbour_is_not_served_when_the_path_names_one_video(
        self, client, karaoke, video_dir
    ):
        """Naming one video is not consent to share the rest of its folder."""
        karaoke.bg_video_path = str(video_dir / "one.mp4")

        assert client.get("/stream/bg_video/two.webm").status_code == 404
        assert client.get("/stream/bg_video/one.mp4").status_code == 200

    @pytest.mark.parametrize(
        "make_path",
        [
            pytest.param(lambda video_dir: None, id="unset"),
            pytest.param(lambda video_dir: str(video_dir / "gone"), id="missing"),
        ],
    )
    def test_a_path_with_no_video_is_404(self, client, karaoke, video_dir, make_path):
        karaoke.bg_video_path = make_path(video_dir)

        assert client.get("/stream/bg_video/one.mp4").status_code == 404


class TestServingACdgBackground:
    """The route the now-playing payload names to show media behind CDG lyrics,
    from the room's folder or, with none, the shipped set."""

    @pytest.fixture
    def app(self):
        return make_route_app(stream_bp, [])

    @pytest.fixture
    def karaoke(self):
        k = MagicMock()
        with patch("pikaraoke.routes.stream.get_karaoke_instance", return_value=k):
            yield k

    def test_serves_a_clip_from_a_custom_folder(self, client, karaoke, video_dir):
        karaoke.cdg_bg_media_path = str(video_dir)

        response = client.get("/stream/cdg_bg_media/one.mp4")

        assert response.status_code == 200
        assert response.get_data(as_text=True) == "first-video"

    def test_serves_an_image_with_its_own_type(self, client, karaoke, video_dir):
        """An image is served as image/*, not announced as a video."""
        (video_dir / "poster.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        karaoke.cdg_bg_media_path = str(video_dir)

        response = client.get("/stream/cdg_bg_media/poster.png")

        assert response.status_code == 200
        assert response.mimetype == "image/png"

    @pytest.mark.parametrize("attempt", ["..%5Csecret.txt", "..\\secret.txt"])
    def test_refuses_a_path_outside_the_folder(self, client, karaoke, video_dir, attempt):
        karaoke.cdg_bg_media_path = str(video_dir)

        response = client.get(f"/stream/cdg_bg_media/{attempt}")

        assert response.status_code == 404
        assert CANARY not in response.get_data(as_text=True)

    def test_falls_back_to_the_shipped_set_without_a_custom_folder(self, client, karaoke, tmp_path):
        karaoke.cdg_bg_media_path = None
        shipped = tmp_path / "shipped"
        shipped.mkdir()
        (shipped / "lights.mp4").write_text("shipped clip", encoding="utf-8")

        with patch("pikaraoke.lib.background_video._curated_cdg_root", return_value=str(shipped)):
            response = client.get("/stream/cdg_bg_media/lights.mp4")

        assert response.status_code == 200
        assert response.get_data(as_text=True) == "shipped clip"


def _rendered_choices(client):
    """The video URLs the splash page offers its player to pick from."""
    page = client.get("/splash").get_data(as_text=True)
    return json.loads(re.search(r"bgVideoChoices: (\[.*?\]),", page).group(1))


class TestChoosingTheVideos:
    """The candidates are settled once, as the page renders; the page picks
    one of them each time it idles."""

    @pytest.fixture
    def app(self):
        return make_route_app(
            splash_bp,
            [
                ("/stream/bg_video/<file>", "stream.stream_bg_video"),
                ("/logo", "images.logo"),
                ("/qrcode", "images.qrcode"),
            ],
        )

    @pytest.fixture
    def karaoke(self):
        k = MagicMock()
        k.is_raspberry_pi = False
        with (
            patch("pikaraoke.routes.splash.get_karaoke_instance", return_value=k),
            patch("pikaraoke.routes.splash.get_site_name", return_value="PiKaraoke"),
        ):
            yield k

    def test_offers_every_video_the_directory_holds_and_nothing_else(
        self, client, karaoke, video_dir
    ):
        karaoke.bg_video_path = str(video_dir)

        assert sorted(_rendered_choices(client)) == [
            "/stream/bg_video/one.mp4",
            "/stream/bg_video/two.webm",
        ]

    def test_a_folder_larger_than_the_limit_still_offers_every_video(self, tmp_path):
        """Shuffled before the cut, so the videos past it get their turn."""
        for name in ("a.mp4", "b.mp4", "c.mp4", "d.mp4"):
            (tmp_path / name).write_text("a video", encoding="utf-8")

        offered = {v for _ in range(20) for v in video_choices(str(tmp_path), limit=2)}

        assert offered == {"a.mp4", "b.mp4", "c.mp4", "d.mp4"}

    def test_a_path_naming_one_video_offers_that_video_alone(self, client, karaoke, video_dir):
        """The only shape --bg-video-path had before directories were supported."""
        karaoke.bg_video_path = str(video_dir / "one.mp4")

        assert _rendered_choices(client) == ["/stream/bg_video/one.mp4"]

    @pytest.mark.parametrize(
        "make_path",
        [
            pytest.param(lambda tmp_path: None, id="unset"),
            pytest.param(lambda tmp_path: str(tmp_path / "gone"), id="missing"),
            pytest.param(lambda tmp_path: str(tmp_path), id="no-videos-in-it"),
        ],
    )
    def test_a_path_with_no_video_leaves_the_page_without_one(
        self, client, karaoke, tmp_path, make_path
    ):
        """Nothing to play beats requesting a video that 404s."""
        (tmp_path / "notes.txt").write_text("not a video", encoding="utf-8")
        karaoke.bg_video_path = make_path(tmp_path)

        assert _rendered_choices(client) == []


class TestPickingACdgBackground:
    """Which media shows behind CDG lyrics, and its kind. The client tolerates
    anything, so an item is named by filename with no size or codec gate: the
    shipped set, or a room's own folder when it has one."""

    @pytest.fixture
    def curated_root(self, tmp_path):
        """Stand in for the shipped set, patched over its real location."""
        root = tmp_path / "curated"
        root.mkdir()
        (root / "lights.mp4").write_text("curated clip", encoding="utf-8")
        with patch("pikaraoke.lib.background_video._curated_cdg_root", return_value=str(root)):
            yield root

    def test_curated_picks_a_shipped_clip(self, curated_root):
        assert pick_cdg_background() == CdgBackground("lights.mp4", "video")

    def test_curated_returns_none_when_the_set_is_empty(self, tmp_path):
        empty = tmp_path / "empty"
        empty.mkdir()
        with patch("pikaraoke.lib.background_video._curated_cdg_root", return_value=str(empty)):
            assert pick_cdg_background() is None

    def test_an_image_is_picked_and_typed(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "poster.png").write_text("image", encoding="utf-8")
        assert pick_cdg_background(str(folder)) == CdgBackground("poster.png", "image")

    def test_non_media_is_ignored(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "clip.mp4").write_text("clip", encoding="utf-8")
        (folder / "notes.txt").write_text("not media", encoding="utf-8")
        assert pick_cdg_background(str(folder)) == CdgBackground("clip.mp4", "video")

    def test_a_custom_folder_overrides_the_curated_set(self, curated_root, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "own.mp4").write_text("clip", encoding="utf-8")
        assert pick_cdg_background(str(folder)) == CdgBackground("own.mp4", "video")

    def test_a_missing_custom_folder_falls_back_to_curated(self, curated_root, tmp_path):
        assert cdg_background_dir(str(tmp_path / "gone")) == str(curated_root)
        assert pick_cdg_background(str(tmp_path / "gone")) == CdgBackground("lights.mp4", "video")

    def test_the_last_item_is_dropped_from_the_draw(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        for name in ("a.mp4", "b.mp4", "c.mp4"):
            (folder / name).write_text("clip", encoding="utf-8")

        for _ in range(20):
            assert pick_cdg_background(str(folder), exclude="b.mp4").name != "b.mp4"

    def test_the_only_item_still_plays_even_when_excluded(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "only.mp4").write_text("clip", encoding="utf-8")

        assert pick_cdg_background(str(folder), exclude="only.mp4") == CdgBackground(
            "only.mp4", "video"
        )


def _probe(codec_name, width=1920, height=1080):
    """A minimal ffprobe result with one video stream."""
    return {
        "streams": [
            {"codec_type": "video", "codec_name": codec_name, "width": width, "height": height}
        ]
    }


class TestPickingAServerCdgBackground:
    """The server composites the background into the live encode, so each
    candidate is probed. A clip composites every frame, so only exact-1080p,
    cheap-codec clips are admitted. A still is scaled to the output once, so any
    size up to a 4K cap is admitted on a cheap codec; a heavy, wrong-sized or
    oversized item would stall startup or exhaust memory, so it is skipped."""

    def test_admits_a_1080p_h264_clip(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "clip.mp4").write_text("clip", encoding="utf-8")
        with patch("pikaraoke.lib.background_video.ffmpeg.probe", return_value=_probe("h264")):
            assert pick_server_cdg_background(str(folder)) == CdgBackground("clip.mp4", "video")

    def test_admits_a_1080p_still(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "poster.png").write_text("image", encoding="utf-8")
        with patch("pikaraoke.lib.background_video.ffmpeg.probe", return_value=_probe("png")):
            assert pick_server_cdg_background(str(folder)) == CdgBackground("poster.png", "image")

    def test_admits_a_still_above_1080p(self, tmp_path):
        """A still is scaled to the output, so its native size need not match."""
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "poster.png").write_text("image", encoding="utf-8")
        probe = _probe("png", width=2752, height=1536)
        with patch("pikaraoke.lib.background_video.ffmpeg.probe", return_value=probe):
            assert pick_server_cdg_background(str(folder)) == CdgBackground("poster.png", "image")

    def test_skips_a_still_past_the_pixel_cap(self, tmp_path):
        """A huge raster would exhaust memory decoding on a small Pi."""
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "poster.png").write_text("image", encoding="utf-8")
        probe = _probe("png", width=10000, height=10000)
        with patch("pikaraoke.lib.background_video.ffmpeg.probe", return_value=probe):
            assert pick_server_cdg_background(str(folder)) is None

    @pytest.mark.parametrize(
        "probe",
        [
            pytest.param(_probe("av1"), id="heavy-codec"),
            pytest.param(_probe("vp9"), id="vp9"),
            pytest.param(_probe("h264", width=3840, height=2160), id="wrong-size"),
        ],
    )
    def test_skips_an_unsuitable_clip(self, tmp_path, probe):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "clip.mp4").write_text("clip", encoding="utf-8")
        with patch("pikaraoke.lib.background_video.ffmpeg.probe", return_value=probe):
            assert pick_server_cdg_background(str(folder)) is None

    def test_passes_over_a_bad_item_to_an_eligible_one(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "huge.mp4").write_text("clip", encoding="utf-8")
        (folder / "good.mp4").write_text("clip", encoding="utf-8")

        def probe(path, *args, **kwargs):
            return _probe("h264") if path.endswith("good.mp4") else _probe("av1")

        with patch("pikaraoke.lib.background_video.ffmpeg.probe", side_effect=probe):
            assert pick_server_cdg_background(str(folder)) == CdgBackground("good.mp4", "video")

    def test_a_failed_probe_skips_the_item(self, tmp_path):
        folder = tmp_path / "mine"
        folder.mkdir()
        (folder / "clip.mp4").write_text("clip", encoding="utf-8")
        with patch(
            "pikaraoke.lib.background_video.ffmpeg.probe", side_effect=Exception("unreadable")
        ):
            assert pick_server_cdg_background(str(folder)) is None
