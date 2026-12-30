"""Core karaoke engine for managing songs, queue, and playback."""

import logging
import os
import socket
import subprocess
import threading
import time
from typing import Any
from urllib.parse import urlsplit

import qrcode
from flask_babel import _
from qrcode.image.pure import PyPNGImage

from pikaraoke.lib import db_backup
from pikaraoke.lib.alert_manager import Alert, AlertManager, socket_payload
from pikaraoke.lib.backup_manager import BackupManager
from pikaraoke.lib.download_cache import DownloadCache
from pikaraoke.lib.download_manager import DownloadManager
from pikaraoke.lib.duration_populator import DurationPopulator
from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.ffmpeg import (
    get_ffmpeg_version,
    is_transpose_enabled,
    supports_hardware_h264_encoding,
)
from pikaraoke.lib.get_platform import (
    get_data_directory,
    get_os_version,
    get_platform,
    is_raspberry_pi,
)
from pikaraoke.lib.karaoke_database import KaraokeDatabase, MetadataStatus
from pikaraoke.lib.keep_awake import KeepAwake
from pikaraoke.lib.library_scanner import LibraryScanner, ScanResult
from pikaraoke.lib.metadata_parser import youtube_id_suffix
from pikaraoke.lib.metadata_providers import (
    confident_match,
    get_provider,
    suggest_metadata,
)
from pikaraoke.lib.network import get_ip
from pikaraoke.lib.play_history_manager import PlayHistoryManager
from pikaraoke.lib.playback_controller import PlaybackController
from pikaraoke.lib.preference_manager import PreferenceManager
from pikaraoke.lib.queue_manager import PLACEHOLDER_SINGERS, QueueManager
from pikaraoke.lib.singer_manager import SingerManager, normalize_name
from pikaraoke.lib.song_manager import SongManager
from pikaraoke.lib.sound_manager import SoundManager
from pikaraoke.lib.url_prefix import append_base_path_to_url
from pikaraoke.lib.wifi_manager import WifiManager
from pikaraoke.lib.youtube_dl import get_youtubedl_version, upgrade_youtubedl
from pikaraoke.version import __version__ as VERSION

# How often the background sweep moves the Pi off its hotspot onto a real network.
_RECONCILE_INTERVAL_SECONDS = 120

# How long to let a network come up at boot before raising the hotspot instead.
_HOTSPOT_STARTUP_GRACE_SECONDS = 20


class SongInUseError(Exception):
    """Raised when a rename targets the file playback has claimed."""


class Karaoke:
    """Main karaoke engine managing songs, queue, and playback.

    This class handles all core karaoke functionality including:
    - Song queue management
    - YouTube video downloading
    - Playback coordination via PlaybackController
    - User preferences
    - QR code generation

    Attributes:
        available_songs: List of available song file paths.
        queue_manager: Queue management for songs.
        playback_controller: Playback state and stream coordination.
        volume: Current volume level (0.0 to 1.0).
    """

    song_manager: SongManager
    queue_manager: QueueManager
    playback_controller: PlaybackController
    singer_manager: SingerManager
    play_history: PlayHistoryManager

    volume: float

    qr_code_path: str | None = None
    base_path: str = os.path.dirname(__file__)
    _countdown: int = 0
    loop_interval: int = 500  # in milliseconds
    default_logo_path: str = os.path.join(base_path, "static", "images", "logo.png")
    default_bg_music_path: str = os.path.join(base_path, "static", "music")
    default_bg_video_path: str = os.path.join(base_path, "static", "video", "night_sea.mp4")
    screensaver_timeout: int

    normalize_audio: bool
    show_splash_clock: bool

    # Download manager for serialized downloads
    download_manager: DownloadManager

    # Microphone manager for server-side mic passthrough
    sound_manager: SoundManager

    # Event system and preferences
    events: EventSystem
    preferences: PreferenceManager

    def __init__(
        self,
        # Non-preference parameters (keep their own defaults)
        additional_ytdl_args: str | None = None,
        bg_music_path: str | None = None,
        bg_video_path: str | None = None,
        cdg_bg_media_path: str | None = None,
        config_file_path: str = "config.ini",
        download_path: str = "/usr/lib/pikaraoke/songs",
        hide_splash_screen: bool | None = None,
        log_level: int = logging.DEBUG,
        logo_path: str | None = None,
        port: int = 5555,
        prefer_hostname: bool | None = None,
        preferred_language: str | None = None,
        room: str = "default",
        socketio=None,
        streaming_format: str = "hls",
        url: str | None = None,
        url_base_path: str = "",
        youtubedl_proxy: str | None = None,
        # Preference parameters (defaults from PreferenceManager.DEFAULTS)
        avsync: float | None = None,
        bg_music_volume: float | None = None,
        browse_results_per_page: int | None = None,
        buffer_size: int | None = None,
        cdg_pixel_scaling: bool | None = None,
        complete_transcode_before_play: bool | None = None,
        disable_bg_music: bool | None = None,
        disable_bg_video: bool | None = None,
        disable_score: bool | None = None,
        enable_fair_queue: bool | None = None,
        enable_mic_passthrough: bool | None = None,
        hide_notifications: bool | None = None,
        hide_overlay: bool | None = None,
        hide_logo: bool | None = None,
        hide_qr_code: bool | None = None,
        hide_session_name: bool | None = None,
        hide_url: bool | None = None,
        high_quality: bool | None = None,
        keep_awake: bool | None = None,
        limit_user_songs_by: int | None = None,
        require_singer_password: bool | None = None,
        normalize_audio: bool | None = None,
        screensaver_timeout: int | None = None,
        show_splash_clock: bool | None = None,
        splash_delay: int | None = None,
        splash_scale: float | None = None,
        volume: float | None = None,
        enable_title_tidy: bool | None = None,
        enable_folder_browsing: bool | None = None,
        backup_path: str | None = None,
        backup_on_startup: bool | None = None,
        keep_backups: int | None = None,
    ) -> None:
        """Initialize the Karaoke instance.

        Args:
            port: HTTP server port number.
            room: This server's room when several share one database.
            download_path: Directory path for downloaded songs.
            hide_url: Hide the URL on the splash screen.
            hide_qr_code: Hide the QR code on the splash screen.
            hide_session_name: Hide the session name under the splash screen logo.
            hide_logo: Hide the logo in the centre of the splash screen.
            hide_notifications: Disable notification popups.
            hide_splash_screen: Run in headless mode.
            high_quality: Download higher quality videos (up to 1080p).
            volume: Default volume level (0.0 to 1.0).
            normalize_audio: Apply loudness normalization.
            complete_transcode_before_play: Buffer entire file before playback.
            buffer_size: Transcode buffer size in KB.
            log_level: Logging level (e.g., logging.DEBUG).
            splash_delay: Seconds to wait between songs.
            youtubedl_proxy: Proxy URL for yt-dlp.
            logo_path: Custom logo image path.
            hide_overlay: Hide video overlay.
            keep_awake: Prevent the host machine from sleeping.
            screensaver_timeout: Screensaver activation delay in seconds.
            splash_scale: Size multiplier for the splash screen overlays.
            url: Override auto-detected URL.
            prefer_hostname: Use hostname instead of IP in URL.
            disable_bg_music: Disable background music.
            bg_music_volume: Background music volume (0.0 to 1.0).
            bg_music_path: Directory for background music files.
            bg_video_path: Path to a background video, or a directory of them.
            disable_bg_video: Disable background video.
            disable_score: Disable score screen.
            limit_user_songs_by: Max songs per user in queue (0 = unlimited).
            enable_fair_queue: Order the queue round-robin so singers take turns.
            avsync: Audio/video sync adjustment in seconds.
            config_file_path: Path to config.ini file.
            cdg_pixel_scaling: Upscale CDG server-side for players that cannot
                pixel-scale video themselves.
            streaming_format: Video streaming format ('hls' or 'mp4').
            browse_results_per_page: Number of search results per page.
            additional_ytdl_args: Additional yt-dlp command arguments.
            socketio: SocketIO instance for real-time event emission.
            preferred_language: Language code for UI (e.g., 'en', 'de_DE').
            enable_folder_browsing: Offer a Folders view on the Songs page.
        """
        logging.basicConfig(
            format="[%(asctime)s] %(levelname)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
            level=int(log_level),
        )

        # Initialize event system and preferences (foundation for all components)
        self.events = EventSystem()
        self.preferences = PreferenceManager(config_file_path, target=self)

        # Platform-specific initializations
        self.platform = get_platform()
        self.os_version = get_os_version()
        self.ffmpeg_version = get_ffmpeg_version()
        self.is_transpose_enabled = is_transpose_enabled()
        self.supports_hardware_h264_encoding = supports_hardware_h264_encoding()
        self.youtubedl_version = get_youtubedl_version()
        self.is_raspberry_pi = is_raspberry_pi()
        self.wifi_manager = WifiManager(self.preferences, self.is_raspberry_pi, events=self.events)
        self._refresh_network_info()

        logging.info("PiKaraoke version: " + VERSION)

        # Set non-preference attributes (not stored in config)
        self.port = port
        # This server's room; stamps the sessions it opens so servers sharing one
        # database keep to their own. 'default' for a lone server.
        self.room = room
        # NOCASE in the database, so "Default" is the default room, not one to announce.
        if room.lower() != "default":
            logging.info(f"Room: {room}")
        self.hide_splash_screen = hide_splash_screen
        # Experimental launch-only gate: must be re-passed each run, never persisted to config.
        self.enable_mic_passthrough = enable_mic_passthrough
        self.download_path = download_path
        self.log_level = log_level
        self.youtubedl_proxy = youtubedl_proxy
        self.additional_ytdl_args = additional_ytdl_args
        self.logo_path = self.default_logo_path if logo_path is None else logo_path
        self.prefer_hostname = prefer_hostname
        self.bg_music_path = self.default_bg_music_path if bg_music_path is None else bg_music_path
        self.bg_video_path = self.default_bg_video_path if bg_video_path is None else bg_video_path
        self.cdg_bg_media_path = cdg_bg_media_path
        self.streaming_format = streaming_format
        self.socketio = socketio
        self.url_override = url
        self.url_base_path = url_base_path
        self.url = self.get_url()

        # Must exist before preferences are applied: the keep_awake setter uses it.
        self._keep_awake = KeepAwake()

        # Load all preference-driven attributes from config (with CLI overrides as fallback)
        cli_args = {k: v for k, v in locals().items() if k != "self"}
        self._load_preferences(**cli_args)

        # Log the settings to debug level
        self.log_settings_to_debug()

        # Initialize database, scanner, and song manager (startup runs at end of __init__)
        self.db = KaraokeDatabase()
        # Empty backup_path means the default location beside the database.
        self.backup_path = self.backup_path or os.path.join(get_data_directory(), "backups")
        self.backup_manager = BackupManager(
            self.db,
            self.backup_path,
            get_keep_count=lambda: self.keep_backups,  # pylint: disable=no-member
        )
        self.song_manager = SongManager(
            self.download_path,
            db=self.db,
            events=self.events,
            # Preference attributes are set on self by PreferenceManager.load().
            get_title_tidy=lambda: self.enable_title_tidy,  # pylint: disable=no-member
        )
        self._scanner = LibraryScanner(self.db)
        self._sync_lock = threading.Lock()
        # Held across "pop the next song and claim it", and by rename_song, so a
        # rename cannot land on a song that has left the queue but is not yet claimed.
        self._playback_lock = threading.Lock()

        self.generate_qr_code()

        # Set preferred language from command line if provided (persists to config)
        if preferred_language:
            self.preferences.set("preferred_language", preferred_language)
            logging.info(f"Setting preferred language to: {preferred_language}")

        # Initialize playback controller for video playback and FFmpeg coordination
        self.playback_controller = PlaybackController(
            preferences=self.preferences,
            events=self.events,
            filename_from_path=self.song_manager.display_name_from_path,
            streaming_format=self.streaming_format,
            base_path=self.url_base_path,
            get_duration=self.db.get_duration,
            cdg_bg_media_path=self.cdg_bg_media_path,
        )

        # Admin alerts: producers raise and clear through the event system;
        # Karaoke owns the socket broadcast, keeping AlertManager socket-free.
        self.alerts = AlertManager()
        self._wire_alerts()

        # Event bridging: the coordinator wires manager events to the UI (SocketIO/notifications).
        self.events.on("notification", self.log_and_send)
        self._relay_to_browser("queue_update")
        self.events.on("now_playing_update", self.update_now_playing_socket)
        self.events.on("playback_started", self.update_now_playing_socket)
        # song_ended carries a reason this listener has no use for.
        self.events.on("song_ended", lambda *_: self.update_now_playing_socket())
        # The splash screen carries the session name and is a display that never
        # reloads, so starting or ending a session has to reach it. Sessions
        # change between songs, when no playback event is coming.
        self.events.on("session_changed", self.update_now_playing_socket)
        # The play log and the session list re-read themselves on this. Separate
        # from now_playing, which also fires on pauses and queue edits that leave
        # the log untouched, and which is emitted before the row is written.
        self._relay_to_browser("play_logged")
        # A Wi-Fi change moves the address: recompute it and push it to every splash.
        self.events.on("network_changed", self.refresh_url)
        self.events.on("skip_requested", lambda: self.playback_controller.skip(False))
        self.events.on("song_downloaded", self.register_downloaded_song)
        self._relay_to_browser("sync_started")
        self._relay_to_browser("sync_finished")

        # Initialize microphone manager for server-side mic passthrough
        self.sound_manager = SoundManager(
            preferences=self.preferences,
            events=self.events,
            enabled=self.enable_mic_passthrough,
        )
        self.sound_manager.start()

        # Initialize queue manager
        self.queue_manager = QueueManager(
            preferences=self.preferences,
            events=self.events,
            get_now_playing_user=lambda: self.playback_controller.now_playing_user,
            filename_from_path=self.song_manager.display_name_from_path,
            get_available_songs=lambda: self.song_manager.songs,
            # Bound late: play history is built below.
            get_turns_taken=lambda: self.play_history.get_turns_taken(),
        )

        # Singers own the one row per performer that plays and favourites hang
        # off; play history resolves names through it and backfills it on start.
        self.singer_manager = SingerManager(
            db=self.db,
            events=self.events,
            song_display_name=self.song_manager.display_name_from_path,
        )

        # Play history recording and reporting (subscribes to song_ended itself)
        self.play_history = PlayHistoryManager(
            db=self.db, events=self.events, singers=self.singer_manager, room=self.room
        )

        # Fills songs.duration as songs are played and queued (subscribes itself).
        self.duration_populator = DurationPopulator(
            db=self.db,
            events=self.events,
            get_now_playing=lambda: (
                self.playback_controller.now_playing_filename,
                self.playback_controller.now_playing_duration,
            ),
        )

        # Initialize and start download manager
        self.download_cache = DownloadCache(
            self.db, self.song_manager, self.is_song_in_use, self._playback_lock
        )
        self._relay_to_browser("playlists_changed")
        self.download_manager = DownloadManager(
            cache=self.download_cache,
            events=self.events,
            preferences=self.preferences,
            song_manager=self.song_manager,
            queue_manager=self.queue_manager,
            download_path=self.download_path,
            youtubedl_proxy=self.youtubedl_proxy,
            additional_ytdl_args=self.additional_ytdl_args,
        )
        self.download_manager.start()

        # Song library startup: warm cache from DB or blocking cold scan
        paths = self.db.get_all_song_paths()
        if paths:
            self.song_manager.songs.update(paths)
            logging.info("Loaded songs from database, syncing in the background")
            self.sync_library()
        else:
            logging.info("No existing database found, scanning song directory")
            result = self._scanner.scan(self.download_path)
            self._apply_scan_result(result)

        if self.backup_on_startup:  # pylint: disable=no-member
            self._startup_backup()

        # Bring up the hotspot if there is no network, then keep sweeping to leave
        # it when a real one appears.
        self._auto_start_hotspot()
        self._start_network_watch()

    def _startup_backup(self) -> None:
        """Write a pre-session backup, never letting a failure block boot."""
        try:
            path = self.backup_manager.backup_if_changed()
            if path:
                logging.info(f"Startup database backup: {path}")
        except (OSError, ValueError) as e:
            logging.error(f"Startup database backup failed: {e}")

    def _apply_scan_result(self, result: ScanResult) -> None:
        """Update SongList and emit notifications after a scan."""
        if result.added or result.moved or result.deleted:
            self.song_manager.songs.update(self.db.get_all_song_paths())
            parts = [
                label
                for count, label in [
                    (result.added, f"{result.added} added"),
                    (result.moved, f"{result.moved} moved"),
                    (result.deleted, f"{result.deleted} removed"),
                ]
                if count
            ]
            self.events.emit("notification", f"Library updated: {', '.join(parts)}", "success")

        if result.circuit_tripped:
            logging.error(
                f"Circuit breaker tripped: >50% of songs missing. "
                f"Drive may be unmounted: {self.download_path}"
            )
            self.events.emit(
                "notification",
                f"Song scan halted: too many songs missing. "
                f"Check your song directory: {self.download_path}. "
                "Click 'Sync Now' to retry after fixing.",
                "danger",
            )
            # The toast fades; a remount later needs a standing signal.
            self.events.emit(
                "alert",
                "library.unmounted",
                "danger",
                # MSG: Admin alert raised when a library scan stops because too many songs are missing.
                _(
                    "The song library stopped syncing - a drive may be unmounted. Reconnect it and sync again."
                ),
                # MSG: Button on the library-unmounted alert; jumps to the Sync Now control.
                _("Sync Now"),
                "#database",
            )
            return

        # A scan that completed without tripping clears the unmounted condition.
        self.events.emit("alert_clear", "library.unmounted")
        logging.info(f"Scan complete: {result}")

    def sync_library(self) -> bool:
        """Trigger a background library scan.

        Used for both warm startup reconciliation and admin 'Sync Now'.
        Returns False if a sync is already in progress.
        """
        if not self._sync_lock.acquire(blocking=False):
            return False
        self.events.emit("sync_started")
        thread = threading.Thread(target=self._background_sync, daemon=True)
        thread.start()
        return True

    def _background_sync(self) -> None:
        try:
            logging.info(f"Background library scan starting: {self.download_path}")
            result = self._scanner.scan(self.download_path)
            self._apply_scan_result(result)
        finally:
            self._sync_lock.release()
            self.events.emit("sync_finished")

    def restore_database(self, dump: dict) -> None:
        """Replace the durable tables from a dump, then resync against the files.

        Raises BackupVersionError before touching anything if the dump was taken
        on a newer schema than this build.
        """
        db_backup.restore_dump(self.db, dump)
        self.song_manager.songs.update(self.db.get_all_song_paths())
        self.events.emit(
            "notification", _("Database restored. Syncing against your songs."), "success"
        )
        self.sync_library()

    def reset_database(self) -> None:
        """Erase the whole database, then rebuild the identity rows from the files."""
        self.db.clear_all_tables()
        self.song_manager.songs.update(self.db.get_all_song_paths())
        self.events.emit(
            "notification", _("Database reset. Rebuilding from your songs."), "warning"
        )
        self.sync_library()

    def _load_preferences(self, **cli_overrides: Any) -> None:
        """Load preference-driven attributes from config file.

        Priority: CLI argument (if provided) > config file > PreferenceManager.DEFAULTS
        """
        self.preferences.apply_all(**cli_overrides)

    @property
    def keep_awake(self) -> bool:
        """Whether the host is being held awake.

        A property so that preference writes acquire or release the wake lock
        immediately, rather than at the next restart.
        """
        return self._keep_awake.active

    @keep_awake.setter
    def keep_awake(self, enabled: bool) -> None:
        if enabled:
            self._keep_awake.start()
        else:
            self._keep_awake.stop()

    def get_url(self):
        """Get the URL for accessing the PiKaraoke web interface.

        On a Pi, waits up to 30 seconds for the network at startup, then picks the
        address preferring ethernet over Wi-Fi when the box is dual-homed. --url
        and --prefer-hostname describe the network the Pi normally lives on, so
        they do not apply while it is on its own hotspot, where guests can only
        reach the AP's own address.

        Returns:
            URL string in format http://ip:port
        """
        if self.is_raspberry_pi:
            # Wait for an address at boot (e.g. when launched from rc.local).
            end_time = int(time.time()) + 30
            while int(time.time()) < end_time:
                if len(subprocess.check_output(["hostname", "-I"]).strip()) >= 7:
                    break
                logging.debug("Couldn't get IP, retrying....")
        self.ip = get_ip(self.platform)

        logging.debug("IP address (for QR code and splash screen): " + self.ip)

        on_hotspot = self.network_info.get("hotspot", False)
        if not on_hotspot and self.url_override is not None:
            logging.debug("Overriding URL with " + self.url_override)
            split_url = urlsplit(self.url_override)
            if split_url.path not in ("", "/"):
                return self.url_override
            return append_base_path_to_url(self.url_override, self.url_base_path)

        if not on_hotspot and self.prefer_hostname:
            url = f"http://{socket.getfqdn().lower()}:{self.port}"
        else:
            url = f"http://{self.ip}:{self.port}"
        return append_base_path_to_url(url, self.url_base_path)

    def log_settings_to_debug(self) -> None:
        """Log all current settings at debug level."""
        output = ""
        for key, value in sorted(vars(self).items()):
            output += f"  {key}: {value}\n"
        logging.debug("\n\n" + output)

    def _draw_qr_code(self, payload: str, path: str) -> None:
        """Draw one QR code payload to a PNG file."""
        qr = qrcode.QRCode(version=1, box_size=1, border=4)
        qr.add_data(payload)
        qr.make()
        img = qr.make_image(image_factory=PyPNGImage)
        img.save(path)  # type: ignore[arg-type]

    def generate_qr_code(self) -> None:
        """Generate a QR code image for the web interface URL."""
        logging.debug("Generating URL QR code")
        # Writable data directory, with the port in the name so instances on one
        # host don't overwrite each other's QR code (see issue #836).
        data_dir = get_data_directory()
        self.qr_code_path = os.path.join(data_dir, f"qrcode-{self.port}.png")
        self._draw_qr_code(self.url, self.qr_code_path)

    def start_wifi_connect(self, name: str, password: str = "") -> None:
        """Join a network in the background, so the phone's request is answered first.

        The attempt tears down the hotspot the phone is on, so it must start only
        after the response has gone out, or the phone loses the server first.
        """

        def task() -> None:
            self.wifi_manager.connect(name, password)

        if self.socketio:
            self.socketio.start_background_task(task)
        else:
            task()

    def refresh_url(self) -> None:
        """Recompute the address and QR code after a network change and push them live."""
        self._refresh_network_info()  # first, so get_url knows whether the hotspot is up
        self.url = self.get_url()
        self.generate_qr_code()
        self.update_network_socket()

    def _refresh_network_info(self) -> None:
        """Cache the hotspot state, so /splash renders it without an nmcli call each time."""
        on_hotspot = self.wifi_manager.supported and self.wifi_manager.state().kind == "hotspot"
        self.network_info = {
            "hotspot": on_hotspot,
            "hotspot_name": self.wifi_manager.hotspot_name if on_hotspot else "",
            "hotspot_password": self.wifi_manager.hotspot_password if on_hotspot else "",
        }

    def update_network_socket(self) -> None:
        """Broadcast the current address and the cached hotspot details to every splash."""
        if not self.socketio:
            return
        self.socketio.emit("network_update", {"url": self.url, **self.network_info}, namespace="/")

    def _auto_start_hotspot(self) -> None:
        """Raise the hotspot only if no network comes up at boot.

        Waits for NetworkManager to finish connecting before deciding, so a Wi-Fi
        link still coming up is not pre-empted - the "wait for an IP" in get_url
        can end early on an unrelated bridge like docker0 that has an address
        while wlan0 is still associating. A real connection that arrives meanwhile
        refreshes the (possibly stale) address.
        """
        if not self.wifi_manager.supported:
            return
        end_time = time.time() + _HOTSPOT_STARTUP_GRACE_SECONDS
        while self.wifi_manager.state().kind == "none" and time.time() < end_time:
            time.sleep(2)
        if self.wifi_manager.state().kind == "none":
            logging.info("No network found at startup; starting the PiKaraoke hotspot.")
            self.wifi_manager.start_hotspot()
        else:
            self.refresh_url()

    def _start_network_watch(self) -> None:
        """React within seconds to a cable or auto-join, and sweep periodically.

        `nmcli monitor` reports a change at once (the cable case), while the sweep
        covers a saved network coming into range, which only an active scan finds
        because the hotspot holds wlan0 and NetworkManager will not switch it.
        """
        if not (self.wifi_manager.supported and self.socketio):
            return
        self._last_network_event = 0.0
        self.socketio.start_background_task(self._nmcli_monitor)
        self.socketio.start_background_task(self._network_loop)

    def _nmcli_monitor(self) -> None:
        """Stamp the time of each NetworkManager change for the loop to act on."""
        # stdbuf forces line buffering so events are not held back in a pipe buffer;
        # plain nmcli is the fallback where stdbuf is absent.
        for command in (["stdbuf", "-oL", "nmcli", "monitor"], ["nmcli", "monitor"]):
            try:
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
            except OSError:
                continue
            if proc.stdout is None:
                continue
            for _line in proc.stdout:  # one or more lines per change
                self._last_network_event = time.monotonic()
            return
        logging.info("Could not start nmcli monitor; relying on the periodic sweep.")

    def _network_loop(self) -> None:
        assert self.socketio is not None  # only started when socketio is present
        last_sweep = time.monotonic()
        while True:
            self.socketio.sleep(2)
            now = time.monotonic()
            event = self._last_network_event
            if event and now - event >= 1.5:
                # A change has settled (trailing debounce): act on it and push the
                # new address live, since a cable or lease we did not initiate still
                # moves the address.
                self._last_network_event = 0.0
                last_sweep = now
                self._reconcile(refresh=True)
            elif now - last_sweep >= _RECONCILE_INTERVAL_SECONDS:
                last_sweep = now
                self._reconcile(refresh=False)

    def _reconcile(self, refresh: bool) -> None:
        try:
            self.wifi_manager.reconcile()
            if refresh:
                self.refresh_url()
        except Exception as e:  # a background sweep must never take the app down
            logging.warning("Wi-Fi reconcile failed: %s", e)

    def send_notification(self, message: str, color: str = "primary") -> None:
        """Send a notification to the web interface.

        Args:
            message: Notification message text.
            color: Bulma color class (primary, warning, success, danger).
        """
        # Color should be bulma compatible: primary, warning, success, danger
        if self.preferences.get_or_default("hide_notifications"):
            return
        # The splash stacks notifications client-side, so the server just fires
        # and keeps no slot to hold or clear.
        if self.socketio:
            self.socketio.emit("notification", f"{message}::is-{color}", namespace="/")

    def log_and_send(self, message: str, category: str = "info") -> None:
        """Log a message and send it as a notification.

        Args:
            message: Message to log and display.
            category: Message category (info, success, warning, danger).
        """
        # Category should be one of: info, success, warning, danger
        if category == "success":
            logging.info(message)
            self.send_notification(message, "success")
        elif category == "warning":
            logging.warning(message)
            self.send_notification(message, "warning")
        elif category == "danger":
            logging.error(message)
            self.send_notification(message, "danger")
        else:
            logging.info(message)
            self.send_notification(message, "primary")

    def is_song_in_use(self, song_path: str) -> bool:
        """True if playback has claimed the file, or it is waiting in the queue."""
        return (
            self.playback_controller.now_playing_filename == song_path
            or self.queue_manager.is_song_in_queue(song_path)
        )

    def rename_song(self, song_path: str, new_name: str) -> str:
        """Rename a song and carry any queue entry over to the new path.

        Raises SongInUseError if playback has claimed the file.
        """
        with self._playback_lock:
            if self.playback_controller.now_playing_filename == song_path:
                raise SongInUseError(song_path)
            new_path = self.song_manager.rename(song_path, new_name)
            requeued = self.queue_manager.update_song_path(
                song_path, new_path, self.song_manager.display_name_from_path(new_path)
            )
        if requeued:
            self.events.emit("queue_update")
        return new_path

    def apply_suggested_rename(self, song_path: str, match: dict, status: str, country: str) -> str:
        """Rename a song to an iTunes match and record how it was settled.

        Re-appends the YouTube id, which dedup and the play log's identity key
        on and which the renamed filename cannot otherwise recover, then renames
        and records the match's year, genre, score and storefront.
        """
        new_name = match["display"] + youtube_id_suffix(song_path)
        new_path = self.rename_song(song_path, new_name)
        year = match.get("year")
        self.db.record_confirmed_match(
            new_path,
            status=status,
            year=int(year) if year else None,
            genre=match.get("genre") or None,
            score=match["score"],
            country=country,
        )
        return new_path

    def rename_singer(self, old_name: str, new_name: str) -> str:
        """Move a singer's name across the queue, the screen, history and their row.

        One operation, beside rename_song() and for the same reason: only here
        can the queue, the song on screen and the stored singer be reached
        together. Returns the outcome for the route to answer with:

          "renamed"  -- old_name owned something, moved onto the free new_name.
          "adopt"    -- old_name owned nothing to move; the device simply takes
                        new_name (a plain cookie write, no server state changed).
          "taken"    -- new_name already belongs to another singer who owns data:
                        that is a merge, which is the admin's, so this refuses.
          "reserved" -- a placeholder system name on either side.

        The route enforces that old_name is the caller's own cookie, so a rename
        is always the singer re-homing their own device; the blank-name refusal
        lives in the route schema.
        """
        old_name = normalize_name(old_name)
        new_name = normalize_name(new_name)
        if old_name.lower() in PLACEHOLDER_SINGERS or new_name.lower() in PLACEHOLDER_SINGERS:
            return "reserved"

        casing_only = old_name.lower() == new_name.lower()
        old_singer = self.singer_manager.find(old_name)
        new_singer = self.singer_manager.find(new_name)

        with self._playback_lock:
            now_playing_matches = (
                self.playback_controller.now_playing_user or ""
            ).lower() == old_name.lower()

            # new_name is a different singer that already exists: a merge.
            if (
                not casing_only
                and new_singer is not None
                and (old_singer is None or new_singer["id"] != old_singer["id"])
            ):
                owns = (
                    old_singer is not None
                    or now_playing_matches
                    or self.queue_manager.has_user(old_name)
                )
                # A name with data cannot climb onto another (that is the admin's
                # merge); a name with nothing just adopts the existing singer.
                return "taken" if owns else "adopt"

            # new_name is free, or this is a change of casing: move everything.
            if old_singer is not None:
                self.singer_manager.rename(old_name, new_name)
            moved = self.queue_manager.rename_singer(old_name, new_name)
            if now_playing_matches:
                self.playback_controller.now_playing_user = new_name
            self.play_history.rename_current_performer(old_name, new_name)
            owned = old_singer is not None or now_playing_matches or moved > 0

        if not owned:
            # Nothing moved: the device is just naming itself, stage A's behaviour.
            return "adopt"
        self.events.emit("queue_update")
        self.events.emit("now_playing_update")
        self.events.emit("play_logged")
        return "renamed"

    def merge_singers(self, loser_name: str, survivor_name: str) -> str:
        """Fold one singer into another -- the admin's irreversible identity-collapse.

        Beside rename_singer() and under the same lock, reaching the queue, the
        screen and the stored singer together. Unlike a rename it writes no
        cookie, which is why it can be the admin's: a device left on the loser's
        name is caught by the tombstone on its next queue-add. Returns "merged",
        "reserved" (a placeholder on either side) or "unknown" (not a live singer).
        """
        loser_name = normalize_name(loser_name)
        survivor_name = normalize_name(survivor_name)
        if (
            loser_name.lower() in PLACEHOLDER_SINGERS
            or survivor_name.lower() in PLACEHOLDER_SINGERS
        ):
            return "reserved"

        with self._playback_lock:
            # Validates both names before anything on the queue or screen moves.
            if not self.singer_manager.merge(loser_name, survivor_name):
                return "unknown"
            self.queue_manager.rename_singer(loser_name, survivor_name)
            if (self.playback_controller.now_playing_user or "").lower() == loser_name.lower():
                self.playback_controller.now_playing_user = survivor_name
            self.play_history.rename_current_performer(loser_name, survivor_name)

        self.events.emit("queue_update")
        self.events.emit("now_playing_update")
        self.events.emit("play_logged")
        return "merged"

    def delete_singer(self, name: str) -> bool:
        """Erase a singer and all their plays -- the admin's irreversible removal.

        Beside merge_singers(), but with no survivor to carry anything onto: the
        singer's plays are destroyed outright, along with the favourites,
        preferences and tombstones their row cascades away. Plays go first --
        the row cannot be removed while one still points at it, plays.singer_id
        having no delete-cascade -- so the system-name refusal has to come
        before that, or a placeholder like Randomizer would have its plays wiped
        before the row delete declined. Returns True when the singer was removed.
        """
        name = normalize_name(name)
        if name.lower() in PLACEHOLDER_SINGERS:
            return False
        singer = self.singer_manager.find(name)
        if singer is None:
            return False
        self.play_history.clear_singer_plays(singer["id"])
        self.singer_manager.delete_singer(name)
        # Open report pages re-read their counts; the in-flight play, if it was
        # theirs, was forgotten as the plays were cleared.
        self.events.emit("play_logged")
        return True

    def _recue_current(self, semitones: int, reason: str) -> bool:
        """Re-enqueue the playing song at the head and end its stream.

        The skip reason holds the play-history row open so this is not logged as
        a second play. Returns False if nothing is playing or the queue refused it.
        """
        filename = self.playback_controller.now_playing_filename
        user = self.playback_controller.now_playing_user
        if filename is None or user is None:
            return False
        queued, message = self.queue_manager.enqueue(filename, user, semitones, True)
        if not queued:
            # Skipping a refused requeue would strand the singer with nothing to restart.
            self.log_and_send(str(message), "danger")
            return False
        self.playback_controller.skip(log_action=False, reason=reason)
        return True

    def transpose_current(self, semitones: int) -> None:
        """Restart the current song in a new key and remember it for the singer.

        Args:
            semitones: Number of semitones to transpose.
        """
        now_playing = self.playback_controller.now_playing
        if now_playing is None:
            logging.warning("Cannot transpose: no song currently playing")
            return
        # _recue_current clears now-playing state, so read it first.
        filename = self.playback_controller.now_playing_filename
        user = self.playback_controller.now_playing_user
        if self._recue_current(semitones, "transpose"):
            self.singer_manager.save_key(user, filename, semitones)
            # MSG: Message shown after the song is transposed, first is the semitones and then the song name
            self.log_and_send(_("Transposing by %s semitones: %s") % (semitones, now_playing))

    def volume_change(self, vol_level: float) -> bool:
        """Set the volume level.

        Args:
            vol_level: Volume level (0.0 to 1.0).

        Returns:
            True after setting volume.
        """
        self.volume = vol_level
        # MSG: Message shown after the volume is changed, will be followed by the volume level
        self.log_and_send(_("Volume: %s") % (int(self.volume * 100)))
        self.update_now_playing_socket()
        return True

    def vol_up(self) -> None:
        """Increase volume by 10%."""
        new_vol = min(self.volume + 0.1, 1.0)
        self.volume_change(new_vol)
        logging.debug(f"Increasing volume by 10%: {self.volume}")

    def vol_down(self) -> None:
        """Decrease volume by 10%."""
        new_vol = max(self.volume - 0.1, 0.0)
        self.volume_change(new_vol)
        logging.debug(f"Decreasing volume by 10%: {self.volume}")

    def skip(self) -> bool:
        """Skip the current song, or drop the song cued to start when autoplay is off.

        With autoplay off a song waits at the head of the queue, not yet popped,
        so skipping it is a queue removal. Either way the room is told, reusing
        the playing skip's notification.

        Returns True if a song was skipped, False if nothing is playing or queued.
        """
        if self.playback_controller.is_playing:
            return self.playback_controller.skip()
        if not self.queue_manager.queue:
            logging.warning("Tried to skip, but nothing is playing or queued!")
            return False
        cued = self.queue_manager.queue[0]
        # MSG: Message shown after the song is skipped, will be followed by song name
        self.events.emit("notification", _("Skip: %s") % cued["title"], "info")
        return self.queue_manager.queue_edit(cued["file"], "delete")

    def restart(self) -> bool:
        """Restart the current song, or re-cue it to wait when autoplay is off.

        Returns True if an action was taken, False if nothing is playing.
        """
        if not self.playback_controller.is_playing:
            logging.warning("Tried to restart, but no file is playing!")
            return False
        now_playing = self.playback_controller.now_playing
        if self.preferences.get_or_default("autoplay"):
            logging.info("Restarting: " + (now_playing or "unknown song"))
            self.playback_controller.restart()
            self.update_now_playing_socket()
            return True
        logging.info("Re-cueing to wait: " + (now_playing or "unknown song"))
        return self._recue_current(self.playback_controller.now_playing_transpose, "restart")

    def stop(self) -> None:
        """Stop the karaoke run loop."""
        self.sound_manager.stop()
        self._keep_awake.stop()
        self.running = False

    def handle_run_loop(self) -> None:
        """Handle one iteration of the main run loop with a sleep interval."""
        time.sleep(self.loop_interval / 1000)

    def _wait_for_next_song(self, seconds: int) -> None:
        """Publish whole seconds from the same loop that delays autoplay."""
        try:
            for remaining in range(seconds * 1000, 0, -self.loop_interval):
                if not self.queue_manager.queue:
                    break
                tick = (remaining + 999) // 1000
                if tick != self._countdown:
                    self._countdown = tick
                    if self.socketio:
                        self.socketio.emit("song_countdown", tick, namespace="/")
                self.handle_run_loop()
        finally:
            if self._countdown:
                self._countdown = 0
                if self.socketio:
                    self.socketio.emit("song_countdown", 0, namespace="/")

    def reset_now_playing(self) -> None:
        """Reset all now playing state to defaults."""
        self.playback_controller.reset_now_playing()
        self.volume = self.preferences.get_or_default("volume")
        self.update_now_playing_socket()

    def get_now_playing(self) -> dict[str, Any]:
        """Get the current playback state.

        Returns:
            Dictionary with now playing info, queue preview, and volume.
        """
        queue = self.queue_manager.queue
        next_song = queue[0] if queue else None
        # The song behind the queue head. While a song plays, the head is the next
        # to play and this is the one after; when a song waits to start, the head
        # IS that waiting song, so this is what Home shows as "next".
        following_song = queue[1] if len(queue) > 1 else None

        # Get playback state from PlaybackController
        playback_state = self.playback_controller.get_now_playing()

        return {
            **playback_state,
            "song_countdown": self._countdown if next_song else 0,
            "up_next": next_song["title"] if next_song else None,
            "next_user": next_song["user"] if next_song else None,
            # Drive the waiting-song panel: the control box when autoplay is off,
            # showing and setting the key the next song will start in.
            "autoplay": self.preferences.get_or_default("autoplay"),
            "up_next_file": next_song["file"] if next_song else None,
            "up_next_transpose": next_song["semitones"] if next_song else 0,
            # The cued song's length, so the focus bar reads before it starts;
            # None until the row is filled, where the bar stays an empty track.
            "up_next_duration": self.db.get_duration(next_song["file"]) if next_song else None,
            "next_after": following_song["title"] if following_song else None,
            "next_after_user": following_song["user"] if following_song else None,
            "volume": self.volume,
            # The splash screen never reloads, so the session name rides this
            # payload rather than being rendered once at page load.
            "session_name": self.play_history.get_current_session_name(),
            # Separate from session_name, which is None for an unnamed session
            # too. The KJ singer field gates on this, and session_changed emits
            # this payload, so starting a session elsewhere updates it live.
            "has_session": self.play_history.has_active_session(),
        }

    def _relay_to_browser(self, event: str) -> None:
        """Forward a payload-free manager event to the browser under the same name.

        The browser is told only that something moved and refetches; socketio is
        optional, so a Karaoke built without one drops the event.
        """
        self.events.on(
            event, lambda: self.socketio.emit(event, namespace="/") if self.socketio else None
        )

    def _wire_alerts(self) -> None:
        self.events.on("alert", self._raise_alert)
        self.events.on("alert_clear", self._clear_alert)

    def _raise_alert(
        self,
        key: str,
        severity: str,
        message: str,
        action_label: str | None = None,
        action_url: str | None = None,
    ) -> None:
        if self.alerts.raise_alert(Alert(key, severity, message, action_label, action_url)):
            self._broadcast_alerts()

    def _clear_alert(self, key: str) -> None:
        if self.alerts.clear(key):
            self._broadcast_alerts()

    def _broadcast_alerts(self) -> None:
        """Push the current count and top severity to the navbar bell."""
        if self.socketio:
            self.socketio.emit("alerts", socket_payload(self.alerts.active()), namespace="/")

    def update_now_playing_socket(self) -> None:
        """Emit now_playing state change via SocketIO."""
        if self.socketio:
            self.socketio.emit("now_playing", self.get_now_playing(), namespace="/")

    def register_downloaded_song(self, song_path: str, youtube_id: str | None) -> None:
        """Add a finished download to the library, then announce it to browsers.

        Registration happens first so the queue link the search page swaps in on
        this event resolves against a song the library already knows about. The
        auto-rename runs before the announce so the link carries the final name.
        """
        self.song_manager.register_song(song_path)
        song_path = self._autorename_download(song_path)
        if self.socketio:
            self.socketio.emit(
                "song_downloaded",
                {"youtube_id": youtube_id, "path": song_path},
                namespace="/",
            )

    def _autorename_download(self, song_path: str) -> str:
        """Rename a just-downloaded song to a confident iTunes match, if enabled.

        New downloads only, never a sweep of an already-organised library.
        Returns the new path when it renames, else the path unchanged. The
        lookup runs here, before the enqueue, so the queue entry lands at the
        final name rather than racing the rename.
        """
        if not self.preferences.get_or_default("enable_autorename_downloads"):
            return song_path
        raw_name = self.song_manager.filename_from_path(song_path, tidy=False)
        country = self.preferences.get("itunes_search_country", "US")
        provider = get_provider(self.preferences, country)
        artist_first = self.preferences.get_or_default("suggestion_name_order") == "artist_title"
        suggestions = suggest_metadata(raw_name, provider=provider, artist_first=artist_first)
        match = confident_match(raw_name, suggestions)
        if match is None:
            return song_path
        proposal = match["display"]
        try:
            new_path = self.apply_suggested_rename(
                song_path, match, MetadataStatus.AUTOMATIC, country
            )
        except (FileExistsError, OSError, SongInUseError) as e:
            logging.warning("Could not auto-rename %s to '%s': %s", song_path, proposal, e)
            return song_path
        logging.info("Auto-renamed download to '%s' on a confident iTunes match", proposal)
        return new_path

    def run(self) -> None:
        """Main run loop - processes queue and plays songs.

        This method blocks until stop() is called or KeyboardInterrupt.
        """
        logging.debug("Starting PiKaraoke run loop")
        logging.info(f"Connect the player host to: {self.url}/splash")
        self.running = True
        while self.running:
            try:
                # The two must agree: a "playing" flag with no song loaded stops
                # the loop below from ever starting one.
                if self.playback_controller.is_playing != (
                    self.playback_controller.now_playing is not None
                ):
                    logging.info("Playback state out of sync, resetting")
                    self.reset_now_playing()

                # Start next song from queue if not currently playing. With
                # autoplay off, the head of the queue waits for a manual start.
                autoplay = self.preferences.get_or_default("autoplay")
                if (
                    len(self.queue_manager.queue) > 0
                    and not self.playback_controller.is_playing
                    and (autoplay or self.playback_controller.start_requested)
                ):
                    self.reset_now_playing()
                    # Splash delay between songs, skipped for the human-driven manual wait
                    if autoplay:
                        splash_delay = self.preferences.get_or_default("splash_delay")
                        self._wait_for_next_song(splash_delay)

                    # Pop song before playback to avoid UI flicker. Released
                    # before play_file, which sleeps for seconds while transcoding.
                    with self._playback_lock:
                        song = self.queue_manager.pop_next()
                        if song:
                            self.playback_controller.claim(song["file"], song["user"])
                    if not song:
                        continue
                    # Show the claimed song as loading: play_file blocks on the
                    # buffer next, and nothing else emits until it returns.
                    self.update_now_playing_socket()
                    result = self.playback_controller.play_file(
                        song["file"], song["user"], song["semitones"]
                    )

                    # play_file() blocks only until the client connects, so this
                    # always lands before the song_ended that completes it.
                    if result.success:
                        song_id, youtube_id = self.db.get_song_identity(song["file"])
                        self.download_cache.played(song_id)
                        self.play_history.record_play(
                            song_id,
                            youtube_id,
                            song["user"],
                            self.song_manager.display_name_from_path(song["file"]),
                        )
                    elif result.error:
                        self.log_and_send(result.error, "danger")
                        # Clear the loading state when the start never completed.
                        self.reset_now_playing()

                self.playback_controller.end_if_overran()
                self.playback_controller.log_output()
                self.handle_run_loop()
            except KeyboardInterrupt:
                logging.warning("Keyboard interrupt: Exiting pikaraoke...")
                self.running = False
