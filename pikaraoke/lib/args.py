"""Command-line argument parsing for PiKaraoke."""

import argparse
import logging
import os

from pikaraoke.lib.get_platform import get_default_dl_dir, get_platform
from pikaraoke.lib.preference_manager import PreferenceManager
from pikaraoke.lib.url_prefix import normalize_url_base_path


def arg_path_parse(path: str | list[str] | None) -> str | None:
    """Convert a path argument to a string.

    Handles argparse nargs="+" which returns a list.

    Args:
        path: Path as string, list of strings, or None.

    Returns:
        Path as a single string (joined with spaces if list), or None.
    """
    if path is None:
        return None
    if isinstance(path, list):
        return " ".join(path)
    return path


def parse_volume(volume: str | float | None, volume_type: str) -> float | None:
    """Parse and validate a volume value.

    Args:
        volume: Volume value as string or float, or None if not provided.
        volume_type: Description of the volume type for error messages.

    Returns:
        Validated volume as float between 0 and 1, or None if not provided.
    """
    if volume is None:
        return None
    parsed_volume = float(volume)
    if parsed_volume > 1 or parsed_volume < 0:
        default = PreferenceManager.DEFAULTS["volume"]
        print(
            f"[ERROR] {volume_type}: {volume} must be between 0 and 1. Setting to default: {default}"
        )
        parsed_volume = default
    return parsed_volume


# Default values for non-preference CLI args only
# Preference defaults are in PreferenceManager.DEFAULTS (single source of truth)
platform = get_platform()
default_port = 5555
default_log_level = logging.INFO
default_prefer_hostname = False
default_config_file_path = "config.ini"
default_streaming_format = "hls"
default_dl_dir = get_default_dl_dir(platform)

# Alias for cleaner help text formatting
_DEFAULTS = PreferenceManager.DEFAULTS


def parse_pikaraoke_args() -> argparse.Namespace:
    """Parse command-line arguments for PiKaraoke.

    Returns:
        Parsed arguments namespace with all configuration options.
    """
    parser = argparse.ArgumentParser(usage="pikaraoke [OPTIONS]")

    # Arguments defaulting to None are preference-backed: PreferenceManager
    # persists them to the config file and only overrides a stored value when
    # the argument is actually passed. The rest are launch-only.

    general = parser.add_argument_group("General")
    general.add_argument(
        "--config-file-path",
        help=f"Path to a config file to load settings from. CLI arguments override and persist to this file. (default: {default_config_file_path})",
        default=default_config_file_path,
        required=False,
    )
    general.add_argument(
        "-l",
        "--log-level",
        help=f"Logging level int value (DEBUG: 10, INFO: 20, WARNING: 30, ERROR: 40, CRITICAL: 50). (default: {default_log_level})",
        default=default_log_level,
        required=False,
    )
    general.add_argument(
        "--preferred-language",
        help="Set the preferred language for the web interface. This will persist across restarts. Available codes: en, de_DE, es_VE, fi_FI, fr_FR, id_ID,it_IT, ja_JP, ko_KR, nl_NL, nb_NO, pt_BR, ru_RU, th_TH, zh_Hans_CN, zh_Hant_TW",
        default=None,
        required=False,
    )
    general.add_argument(
        "--enable-swagger",
        action="store_true",
        help="Enable Swagger API documentation at /apidocs.",
        required=False,
    )
    general.add_argument(
        "--dolphly",
        action="store_true",
        help="Enable top-secret DOLPHLY mode.",
        required=False,
    )

    server = parser.add_argument_group("Server and network")
    server.add_argument(
        "-p",
        "--port",
        help=f"Desired http port (default: {default_port})",
        default=default_port,
        type=int,
        required=False,
    )
    server.add_argument(
        "--room",
        help="Name this server's room when several servers share one database. Stamped on the sessions it opens, so one server does not end another's night and each splash shows its own room's session. (default: a single shared room named 'default')",
        default="default",
        required=False,
    )
    server.add_argument(
        "-u",
        "--url",
        help="Override the displayed IP address with a supplied URL. This argument should include port, if necessary",
        default=None,
        required=False,
    )
    server.add_argument(
        "--base-path",
        help="URL path prefix for reverse proxy deployments (e.g., /karaoke). Requires a reverse proxy to handle the path routing; PiKaraoke only generates correct URLs with this prefix.",
        default="",
        type=normalize_url_base_path,
        required=False,
    )
    server.add_argument(
        "--prefer-hostname",
        action="store_true",
        help=f"Use the local hostname instead of the IP as the connection URL. Use at your discretion: mDNS is not guaranteed to work on all LAN configurations. (default: {default_prefer_hostname})",
        default=default_prefer_hostname,
        required=False,
    )
    server.add_argument(
        "--admin-password",
        help="Administrator password for the web UI: player controls, song editing, shutdown. Saved when passed, so it also resets a forgotten one; pass it with no value to clear it. Unset, everyone is an admin.",
        nargs="?",
        const="",
        default=None,
        required=False,
    )
    server.add_argument(
        "--hotspot-password",
        help="Preset the Wi-Fi hotspot password (8-63 characters) the Pi broadcasts when it finds no network. Raspberry Pi only; a random password is used if unset.",
        default=None,
        required=False,
    )

    library = parser.add_argument_group("Song library and downloads")
    library.add_argument(
        "-d",
        "--download-path",
        nargs="+",
        help=f"Desired path for downloaded songs. (default: {default_dl_dir})",
        default=default_dl_dir,
        required=False,
    )
    library.add_argument(
        "--youtubedl-proxy",
        help="Proxy server to use for yt-dlp, in case blocked by a firewall",
        required=False,
    )
    library.add_argument(
        "--ytdl-args",
        help='Additional arguments to pass to yt-dlp, as a single string. Attach the value with an equals sign, or its leading dashes are read as PiKaraoke arguments (Example: --ytdl-args="--sleep-requests 1.5")',
        required=False,
    )
    library.add_argument(
        "--skip-youtubedl-upgrade",
        "--skip-ytdl-upgrade",
        action="store_true",
        help="Skip automatic yt-dlp upgrade check on startup.",
        required=False,
    )
    library.add_argument(
        "--high-quality",
        action="store_true",
        help="Download higher quality video. May cause CPU, download speed, and other performance issues",
        required=False,
    )
    library.add_argument(
        "--enable-folder-browsing",
        action="store_true",
        help="Let users browse the song library by the folders it is stored in. Adds a Folders view to the Songs page when the library has subdirectories.",
        required=False,
    )

    backup = parser.add_argument_group("Backup and restore")
    backup.add_argument(
        "--backup-path",
        nargs="+",
        help="Directory for database backups. Point it at a mounted USB or NAS to write backups off the SD card. Persists to the config file. (default: a 'backups' folder beside the database)",
        default=None,
        required=False,
    )

    splash = parser.add_argument_group("Splash screen")
    splash.add_argument(
        "--hide-splash-screen",
        "--headless",
        action="store_true",
        help="Headless mode. Don't launch the splash screen/player on the pikaraoke server",
        required=False,
    )
    splash.add_argument(
        "--window-size",
        help="Desired window geometry in pixels for headed mode, specified as width,height (Example: --window-size 800,600). Only works on Chromium browsers. Disables kiosk fullscreen mode. This can be used to open a windowed mode splash screen and move it to an external monitor where it can be fullscreened from the menu or a keyboard shortcut (F11 key, or control+cmd+f on Mac).",
        default=0,
        required=False,
    )
    splash.add_argument(
        "--external-monitor",
        action="store_true",
        help="Experimental: Launch the splash screen on an external monitor by positioning window at x=2000. Useful for dual-monitor setups. Only works on Chromium browsers and possibly only windows.",
        required=False,
    )
    splash.add_argument(
        "--logo-path",
        nargs="+",
        help="Path to a custom logo image file for the splash screen. Recommended dimensions ~ 2048x1024px",
        default=None,
        required=False,
    )
    splash.add_argument(
        "--hide-url",
        action="store_true",
        help="Hide the URL from the splash screen.",
        required=False,
    )
    splash.add_argument(
        "--hide-qr-code",
        action="store_true",
        help="Hide the QR code from the splash screen.",
        required=False,
    )
    splash.add_argument(
        "--hide-session-name",
        action="store_true",
        help="Hide the karaoke session name shown under the splash screen logo.",
        required=False,
    )
    splash.add_argument(
        "--hide-logo",
        action="store_true",
        help="Hide the logo in the centre of the splash screen.",
        required=False,
    )
    splash.add_argument(
        "--hide-overlay",
        action="store_true",
        help="Hide all overlays that show on top of video, including current/next song, pikaraoke QR code and IP",
        required=False,
    )
    splash.add_argument(
        "--hide-notifications",
        action="store_true",
        help="Hide notifications from the splash screen.",
        required=False,
    )
    splash.add_argument(
        "--show-splash-clock",
        action="store_true",
        help="Show the digital clock on the splash screen.",
        required=False,
    )
    splash.add_argument(
        "--disable-score",
        action="store_true",
        help="Disable the score screen shown after each song.",
        required=False,
    )
    splash.add_argument(
        "-s",
        "--splash-delay",
        help=f"Delay during splash screen between songs (in secs). (default: {_DEFAULTS['splash_delay']})",
        default=None,
        type=int,
        required=False,
    )
    splash.add_argument(
        "-t",
        "--screensaver-timeout",
        help=f"Delay before the screensaver begins (in secs). Set to 0 to disable screensaver. (default: {_DEFAULTS['screensaver_timeout']})",
        default=None,
        type=int,
        required=False,
    )
    splash.add_argument(
        "--splash-scale",
        help=f"Size multiplier for the splash screen overlays, such as 1.5 for a large TV viewed from across the room. A ?scale= parameter on the splash screen URL overrides it for that screen. (default: {_DEFAULTS['splash_scale']})",
        default=None,
        type=float,
        required=False,
    )
    splash.add_argument(
        "--keep-awake",
        action="store_true",
        help="Prevent the host machine from sleeping while PiKaraoke is running. Especially useful when headless, where no local player window keeps the system awake.",
        required=False,
    )

    background = parser.add_argument_group("Background music and video")
    background.add_argument(
        "--bg-music-path",
        nargs="+",
        help="Path to custom background music for the splash screen: either a single mp3 or mp4 track, or a directory of them to be played in a random order.",
        default=None,
        required=False,
    )
    background.add_argument(
        "--bg-video-path",
        nargs="+",
        help="Path to a custom background video for the splash screen. Either a single mp4, m4v or webm file, or a directory of them, one of which is picked at random each time the splash screen returns.",
        default=None,
        required=False,
    )
    background.add_argument(
        "--cdg-bg-media-path",
        nargs="+",
        help="Folder of your own images and/or videos to show behind CDG (MP3+G) lyrics; enables the CDG background setting, off until this is set. Videos: MP4 (H.264), .m4v, .webm. Images (no video to decode, so the choice for a weak player): .jpg, .png, .webp, .gif.",
        default=None,
        required=False,
    )
    background.add_argument(
        "--disable-bg-music",
        action="store_true",
        help="Disable background music on splash screen",
        required=False,
    )
    background.add_argument(
        "--disable-bg-video",
        action="store_true",
        help="Disable background video on splash screen",
        required=False,
    )
    background.add_argument(
        "--bg-music-volume",
        help=f"Set the volume of background music on splash screen. A value between 0 and 1. (default: {_DEFAULTS['bg_music_volume']})",
        default=None,
        required=False,
    )

    playback = parser.add_argument_group("Playback and audio")
    playback.add_argument(
        "-v",
        "--volume",
        help=f"Set initial player volume. A value between 0 and 1. (default: {_DEFAULTS['volume']})",
        default=None,
        required=False,
    )
    playback.add_argument(
        "-n",
        "--normalize-audio",
        help="Normalize volume. May cause performance issues on slower devices",
        action="store_true",
        required=False,
    )
    playback.add_argument(
        "-c",
        "--complete-transcode-before-play",
        action="store_true",
        help="Wait for ffmpeg video transcoding to fully complete before playback begins. Transcoding occurs when you have normalization on, play a cdg file, or change key. May improve performance and browser compatibility (Safari, Firefox), but will significantly increase the delay before playback begins. On modern hardware, the delay is likely negligible.",
        required=False,
    )
    playback.add_argument(
        "-b",
        "--buffer-size",
        help=f"Buffer size for transcoded video (in kilobytes). Increase if you experience songs cutting off early. Higher size will transcode more of the file before streaming it to the client. This will increase the delay before playback begins. This value is ignored if --complete-transcode-before-play was specified. (default: {_DEFAULTS['buffer_size']})",
        default=None,
        type=int,
        required=False,
    )
    playback.add_argument(
        "--avsync",
        help=f"Use avsync (in seconds) if the audio and video streams are out of sync. (negative = advances audio | positive = delays audio) (default: {_DEFAULTS['avsync']})",
        default=None,
        required=False,
    )
    playback.add_argument(
        "--cdg-pixel-scaling",
        help="Sharpen CDG server-side for players that render it soft. Uses more CPU.",
        action="store_true",
        required=False,
    )
    playback.add_argument(
        "--streaming-format",
        help=f"Video streaming format: 'hls' (HLS with fMP4 segments) or 'mp4' (pushes mp4 directly to the browser - legacy format that might work better on some configurations). (default: {default_streaming_format})",
        choices=["hls", "mp4"],
        default=default_streaming_format,
        required=False,
    )
    playback.add_argument(
        "--enable-mic-passthrough",
        action="store_true",
        help="Enable experimental server-side microphone passthrough so singers can hear themselves through the karaoke speakers.",
        required=False,
    )

    queue = parser.add_argument_group("Queue")
    queue.add_argument(
        "--limit-user-songs-by",
        help=f"Limit the number of songs a user can add to queue. User name 'Pikaraoke' is always unlimited (default: {_DEFAULTS['limit_user_songs_by']} = unlimited)",
        default=None,
        required=False,
    )
    queue.add_argument(
        "--disable-autoplay",
        action="store_true",
        help="Wait for a manual start before each song instead of playing the next in the queue automatically. The upcoming song sits on the splash screen with a Play button until an admin starts it.",
        required=False,
    )
    queue.add_argument(
        "--enable-fair-queue",
        action="store_true",
        help="Order the queue round-robin, so that singers take turns rather than the queue running first-come-first-served. Singers are ranked by the turns they have already had tonight.",
        required=False,
    )
    queue.add_argument(
        "--require-singer-password",
        action="store_true",
        help="Require every singer to lock their name with a password before queueing a song or saving a favourite. Off by default, where naming yourself is open and a password is an opt-in upgrade.",
        required=False,
    )

    args = parser.parse_args()

    # Additional sanitization of args (only process if provided)
    if args.volume is not None:
        args.volume = parse_volume(args.volume, "Volume")
    if args.bg_music_volume is not None:
        args.bg_music_volume = parse_volume(args.bg_music_volume, "Background Music Volume")
    if args.limit_user_songs_by is not None:
        args.limit_user_songs_by = int(args.limit_user_songs_by)

    logo_path = arg_path_parse(args.logo_path)
    bg_music_path = arg_path_parse(args.bg_music_path)
    bg_video_path = arg_path_parse(args.bg_video_path)
    cdg_bg_media_path = arg_path_parse(args.cdg_bg_media_path)

    if args.dolphly:
        logo_path = os.path.join(os.path.dirname(__file__), "..", "static", "images", "dolphly.png")
        bg_video_path = os.path.join(
            os.path.dirname(__file__), "..", "static", "video", "the_drive_by_visualdon.mp4"
        )

    if bg_video_path is not None and not os.path.exists(bg_video_path):
        print(f"Background video not found: {bg_video_path}. Using the default.")
        bg_video_path = None

    if cdg_bg_media_path is not None and not os.path.isdir(cdg_bg_media_path):
        print(f"CDG background directory not found: {cdg_bg_media_path}. Using the built-in set.")
        cdg_bg_media_path = None

    dl_path = os.path.expanduser(arg_path_parse(args.download_path) or default_dl_dir)

    backup_path = arg_path_parse(args.backup_path)
    if backup_path is not None:
        backup_path = os.path.expanduser(backup_path)

    args.logo_path = logo_path
    args.bg_music_path = bg_music_path
    args.bg_video_path = bg_video_path
    args.cdg_bg_media_path = cdg_bg_media_path
    args.download_path = dl_path
    args.backup_path = backup_path

    return args
