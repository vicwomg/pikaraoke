"""Unit tests for ffmpeg module."""

from unittest.mock import MagicMock, patch

import pytest

from pikaraoke.lib.ffmpeg import (
    build_ffmpeg_cmd,
    get_ffmpeg_version,
    get_media_duration,
    is_ffmpeg_installed,
    is_transpose_enabled,
    supports_hardware_h264_encoding,
)


class TestGetFfmpegVersion:
    """Tests for the get_ffmpeg_version function."""

    def test_version_parsed_correctly(self):
        """Test parsing FFmpeg version from output."""
        mock_result = MagicMock()
        mock_result.stdout = "ffmpeg version 5.1.2 Copyright (c) 2000-2022"

        with patch("subprocess.run", return_value=mock_result):
            result = get_ffmpeg_version()
            assert result == "5.1.2"

    def test_ffmpeg_not_installed(self):
        """Test handling when FFmpeg is not installed."""
        with patch("subprocess.run", side_effect=FileNotFoundError):
            result = get_ffmpeg_version()
            assert result == "FFmpeg is not installed"

    def test_unable_to_parse_version(self):
        """Test handling when version can't be parsed."""
        mock_result = MagicMock()
        mock_result.stdout = "unexpected format"

        with patch("subprocess.run", return_value=mock_result):
            result = get_ffmpeg_version()
            assert result == "Unable to parse FFmpeg version"


class TestIsTransposeEnabled:
    """Tests for the is_transpose_enabled function."""

    def test_rubberband_available(self):
        """Test when rubberband filter is available."""
        mock_result = MagicMock()
        mock_result.stdout = b"... rubberband ... other filters"

        with patch("subprocess.run", return_value=mock_result):
            assert is_transpose_enabled() is True

    def test_rubberband_not_available(self):
        """Test when rubberband filter is not available."""
        mock_result = MagicMock()
        mock_result.stdout = b"aecho, aresample, volume"

        with patch("subprocess.run", return_value=mock_result):
            assert is_transpose_enabled() is False

    def test_ffmpeg_not_installed(self):
        """Test when FFmpeg is not installed."""
        with patch("subprocess.run", side_effect=FileNotFoundError):
            assert is_transpose_enabled() is False


class TestBuildFfmpegCmdCdg:
    """Tests for where build_ffmpeg_cmd reads CDG graphics from."""

    def _fr(self, cdg_file_path=None, cdg_stream=None, duration=183.4):
        fr = MagicMock()
        fr.file_path = "/songs/song.mp3"
        fr.file_extension = ".mp3"
        fr.cdg_file_path = cdg_file_path
        fr.cdg_stream = cdg_stream
        fr.duration = duration
        fr.output_file = "/tmp/1.m3u8"
        fr.init_filename = "1_init.mp4"
        fr.segment_pattern = "/tmp/1_segment_%03d.m4s"
        return fr

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_reads_cdg_file(self, mock_hw):
        args = build_ffmpeg_cmd(self._fr(cdg_file_path="/songs/song.cdg")).get_args()
        assert "/songs/song.cdg" in args
        assert "pipe:" not in args

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_reads_decoded_mcg_from_stdin(self, mock_hw):
        args = build_ffmpeg_cmd(self._fr(cdg_stream=b"cdg stream")).get_args()
        pipe = args.index("pipe:")
        assert args[pipe - 4 : pipe + 1] == ["-f", "cdg", "-copyts", "-i", "pipe:"]

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_cdg_upscaled_when_pixel_scaling_on(self, mock_hw):
        """With pixel scaling on, CDG is nearest-neighbor upscaled server-side."""
        args = build_ffmpeg_cmd(
            self._fr(cdg_file_path="/songs/song.cdg"), cdg_pixel_scaling=True
        ).get_args()
        assert "scale=-1:1080:flags=neighbor" in " ".join(args)

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_cdg_not_upscaled_by_default(self, mock_hw):
        """Off by default: no server-side scale, so a weak kiosk can decode it."""
        args = build_ffmpeg_cmd(self._fr(cdg_file_path="/songs/song.cdg")).get_args()
        assert "neighbor" not in " ".join(args)

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_cdg_trims_to_the_exact_audio_length(self, mock_hw):
        """The padded CDG video runs long, so -t trims the output back to the
        exact audio length (the reused probe result), unrounded."""
        graph = " ".join(build_ffmpeg_cmd(self._fr(cdg_file_path="/songs/song.cdg")).get_args())
        assert "-t 183.4" in graph
        assert "-shortest" not in graph

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_hls_forces_keyframes_at_the_segment_length(self, mock_hw):
        """A keyframe every hls_time, so segments are cut to the requested
        length and playback does not wait for x264's default 10s GOP."""
        graph = " ".join(build_ffmpeg_cmd(self._fr(cdg_file_path="/songs/song.cdg")).get_args())
        assert "-hls_time 3" in graph
        assert "-force_key_frames expr:gte(t,n_forced*3)" in graph

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_hls_omits_forced_keyframes_for_a_copied_stream(self, mock_hw):
        """A direct-play .mp4 copies its video, so there is no encoder to force
        keyframes on; the flag is omitted rather than passed and ignored."""
        fr = self._fr()
        fr.file_path = "/songs/song.mp4"
        fr.file_extension = ".mp4"
        fr.cdg_file_path = None
        graph = " ".join(build_ffmpeg_cmd(fr).get_args())
        assert "-vcodec copy" in graph
        assert "-hls_time 3" in graph
        assert "force_key_frames" not in graph

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_composites_background_when_pixel_scaling_and_a_clip(self, mock_hw):
        """With pixel scaling on and a clip, the CDG is keyed, rimmed and overlaid
        on a looping background in one encode (for players that cannot key it)."""
        fr = self._fr(cdg_file_path="/songs/song.cdg")
        fr.duration_exact = 120.0
        graph = " ".join(
            build_ffmpeg_cmd(
                fr,
                cdg_pixel_scaling=True,
                cdg_background_path="/bg/clip.mp4",
                cdg_background_is_image=False,
            ).get_args()
        )
        assert "-stream_loop -1 -i /bg/clip.mp4" in graph
        assert "scale=-1:1080:flags=neighbor" in graph
        assert "colorkey=0x000000" in graph
        assert "split=3" in graph
        assert "alphaextract" in graph and "alphamerge" in graph and "dilation" in graph
        assert "overlay" in graph
        # Full-frame photographic output, so the 500k CDG graphics tier is gone.
        assert "-b:v 5M" in graph
        assert "-b:v 500k" not in graph

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_composites_a_still_background_scaled_once_then_looped(self, mock_hw):
        """A still is scaled to cover 1920x1080 once, then the single frame is
        looped (not stream_loop), so the resize never runs per frame; -t trims."""
        fr = self._fr(cdg_file_path="/songs/song.cdg")
        fr.duration_exact = 120.0
        graph = " ".join(
            build_ffmpeg_cmd(
                fr,
                cdg_pixel_scaling=True,
                cdg_background_path="/bg/poster.png",
                cdg_background_is_image=True,
            ).get_args()
        )
        assert "scale=1920:1080:force_original_aspect_ratio=increase" in graph
        assert "crop=1920:1080" in graph
        assert "loop=loop=-1:size=1" in graph
        assert "-stream_loop" not in graph

    @patch("pikaraoke.lib.ffmpeg.supports_hardware_h264_encoding", return_value=False)
    def test_no_composite_without_pixel_scaling_even_with_a_background(self, mock_hw):
        """Off the pixel-scaling path the client keys the CDG, so the background
        is never fed into the encode and the plain 500k CDG render stands."""
        fr = self._fr(cdg_file_path="/songs/song.cdg")
        graph = " ".join(
            build_ffmpeg_cmd(
                fr, cdg_pixel_scaling=False, cdg_background_path="/bg/clip.mp4"
            ).get_args()
        )
        assert "/bg/clip.mp4" not in graph
        assert "colorkey" not in graph
        assert "-b:v 500k" in graph


class TestSupportsHardwareH264Encoding:
    """Tests for the supports_hardware_h264_encoding function."""

    def test_x86_returns_false(self):
        """Test that x86 architecture returns False."""
        with patch("platform.machine", return_value="x86_64"):
            assert supports_hardware_h264_encoding() is False

    def test_intel_returns_false(self):
        """Test that Intel architecture returns False."""
        with patch("platform.machine", return_value="i686"):
            assert supports_hardware_h264_encoding() is False

    def test_arm_with_encoder(self):
        """Test ARM with h264_v4l2m2m available."""
        mock_result = MagicMock()
        mock_result.stdout = b"h264_v4l2m2m encoder available"

        with patch("platform.machine", return_value="aarch64"):
            with patch("subprocess.run", return_value=mock_result):
                assert supports_hardware_h264_encoding() is True

    def test_arm_without_encoder(self):
        """Test ARM without h264_v4l2m2m available."""
        mock_result = MagicMock()
        mock_result.stdout = b"libx264 encoder only"

        with patch("platform.machine", return_value="armv7l"):
            with patch("subprocess.run", return_value=mock_result):
                assert supports_hardware_h264_encoding() is False

    def test_arm_ffmpeg_not_found(self):
        """Test ARM when FFmpeg is not installed."""
        with patch("platform.machine", return_value="aarch64"):
            with patch("subprocess.run", side_effect=FileNotFoundError):
                assert supports_hardware_h264_encoding() is False


class TestIsFfmpegInstalled:
    """Tests for the is_ffmpeg_installed function."""

    def test_ffmpeg_installed(self):
        """Test when FFmpeg is installed."""
        with patch("subprocess.run", return_value=MagicMock()):
            assert is_ffmpeg_installed() is True

    def test_ffmpeg_not_installed(self):
        """Test when FFmpeg is not installed."""
        with patch("subprocess.run", side_effect=FileNotFoundError):
            assert is_ffmpeg_installed() is False


class TestGetMediaDuration:
    """Tests for the get_media_duration function."""

    def test_returns_exact_duration(self):
        """Duration is returned unrounded: the CDG -t trim reuses it and needs
        sub-second precision to avoid clipping the end."""
        with patch("pikaraoke.lib.ffmpeg.ffmpeg.probe") as mock_probe:
            mock_probe.return_value = {"format": {"duration": "183.456"}}
            result = get_media_duration("/path/to/video.mp4")
            assert result == 183.456

    def test_returns_none_on_probe_error(self):
        """Test that None is returned when probe fails."""
        with patch("pikaraoke.lib.ffmpeg.ffmpeg.probe") as mock_probe:
            mock_probe.side_effect = Exception("Probe failed")
            result = get_media_duration("/path/to/invalid.mp4")
            assert result is None

    def test_returns_none_on_missing_duration(self):
        """Test that None is returned when duration key is missing."""
        with patch("pikaraoke.lib.ffmpeg.ffmpeg.probe") as mock_probe:
            mock_probe.return_value = {"format": {}}
            result = get_media_duration("/path/to/video.mp4")
            assert result is None

    def test_handles_integer_duration(self):
        """Test handling of integer duration value."""
        with patch("pikaraoke.lib.ffmpeg.ffmpeg.probe") as mock_probe:
            mock_probe.return_value = {"format": {"duration": "120"}}
            result = get_media_duration("/path/to/video.mp4")
            assert result == 120

    def test_refuses_leading_dash_without_calling_ffprobe(self):
        """A filename starting with '-' would be parsed by ffprobe as an option."""
        with patch("pikaraoke.lib.ffmpeg.ffmpeg.probe") as mock_probe:
            assert get_media_duration("-version") is None
            mock_probe.assert_not_called()


class TestIsTransposeEnabledIndexError:
    """Additional tests for is_transpose_enabled IndexError handling."""

    def test_index_error_returns_false(self):
        """Test that IndexError returns False."""
        with patch("subprocess.run", side_effect=IndexError):
            assert is_transpose_enabled() is False


class TestSupportsHardwareH264EncodingIndexError:
    """Additional tests for supports_hardware_h264_encoding IndexError handling."""

    def test_index_error_returns_false(self):
        """Test that IndexError on ARM returns False."""
        with patch("platform.machine", return_value="aarch64"):
            with patch("subprocess.run", side_effect=IndexError):
                assert supports_hardware_h264_encoding() is False
