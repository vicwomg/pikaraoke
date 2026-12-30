"""Exercise playlist HTTP permissions with real SQLite, singer locks and queue."""

from types import SimpleNamespace
from urllib.parse import quote

import pytest
from flask_babel import Babel
from flask_socketio import SocketIO

from pikaraoke.lib.auth import install_auth_gate
from pikaraoke.lib.download_manager import DownloadManager
from pikaraoke.lib.events import EventSystem
from pikaraoke.lib.karaoke_database import KaraokeDatabase
from pikaraoke.lib.queue_manager import QueueManager
from pikaraoke.lib.singer_manager import SingerManager
from pikaraoke.lib.song_manager import SongManager
from tests.conftest import PIKARAOKE_PACKAGE, StubAdminAuth

URL = "/api/playlists"


def setup_room(app):
    db = KaraokeDatabase(":memory:")
    events = EventSystem()
    songs = SongManager("/music", db, events)
    for path in ["/music/A & B.mp4", "/music/Blue.mp4", "/music/C.mp4"]:
        db.execute("INSERT INTO songs(file_path, format) VALUES (?, 'mp4')", (path,))
        songs.songs.add(path)
    prefs = {"limit_user_songs_by": 0, "enable_fair_queue": False}
    k = SimpleNamespace(
        db=db,
        singer_manager=SingerManager(db, events, songs.display_name_from_path),
        song_manager=songs,
        queue_manager=QueueManager(SimpleNamespace(get_or_default=prefs.get), events),
        enable_folder_browsing=False,
        browse_results_per_page=30,
    )
    k.download_manager = DownloadManager(
        events, k.queue_manager._preferences, songs, k.queue_manager, "/music"
    )
    app.config.update(
        SECRET_KEY="test", ADMIN_AUTH=StubAdminAuth(True), SITE_NAME="Test", KARAOKE_INSTANCE=k
    )
    app.template_folder = str(PIKARAOKE_PACKAGE / "templates")
    app.static_folder = str(PIKARAOKE_PACKAGE / "static")
    app.jinja_env.globals.update(
        is_admin=lambda: False,
        wifi_supported=lambda: False,
        active_session_name=lambda: "",
        has_active_session=lambda: False,
        favourite_paths=lambda: set(),
        url_escape=quote,
        filename_from_path=songs.display_name_from_path,
        base_path="",
        socketio_path="/socket.io",
        cookie_path="/",
        singer_name_max_length=30,
        languages={},
        system_singers=[],
    )
    Babel(app)
    install_auth_gate(app)
    return SocketIO(app, async_mode="threading")


@pytest.fixture
def room(real_app):
    setup_room(real_app)
    yield real_app
    real_app.config["KARAOKE_INSTANCE"].db.close()


def login(room, name):
    client = room.test_client()
    response = client.post("/api/singer/password", data={"name": name, "password": "testonly"})
    assert response.status_code == 200, response.data
    client.set_cookie("user", name)
    return client


def create(client):
    response = client.post(URL, json={"name": "Party"})
    assert response.status_code == 201, response.data
    return URL + "/" + str(response.json["id"])


def test_identity(room):
    anon = room.test_client()
    assert anon.get("/playlists").status_code == 200
    assert anon.get(URL).status_code == 401
    alice = login(room, "Alice")
    url = create(alice)
    anon.set_cookie("user", "Alice")
    assert anon.get(url).status_code == 401
    alice.set_cookie("user", "Bob")
    assert alice.get(url).status_code == 401
    alice.set_cookie("user", "Alice")
    room.config["KARAOKE_INSTANCE"].singer_manager.clear_password("Alice")
    assert alice.get(url).status_code == 401


def test_order_and_queue(room):
    alice = login(room, "Alice")
    url = create(alice)
    assert alice.post(URL, json={"name": "party"}).status_code == 409
    assert alice.post(url + "/songs", json={"path": "/missing.mp4"}).status_code == 404
    for name in ["A & B", "Blue", "C"]:
        assert alice.post(url + "/songs", json={"path": f"/music/{name}.mp4"}).status_code == 200
    order = {"previous": [1, 2, 3], "songs": [3, 2, 1]}
    assert alice.put(url + "/order", json=order).status_code == 200
    assert alice.put(url + "/order", json=order).status_code == 409
    queue = room.config["KARAOKE_INSTANCE"].queue_manager.queue
    assert not queue
    assert alice.post(url + "/queue", json={"entry_id": 3}).json["added"] == 1
    assert alice.post(url + "/queue", json={}).json["skipped"] == 1
    assert [item["file"] for item in queue] == [
        "/music/C.mp4",
        "/music/Blue.mp4",
        "/music/A & B.mp4",
    ]
    queue.clear()
    assert alice.post(url + "/queue", json={"shuffle": True}).json["added"] == 3
    assert [s["song_id"] for s in alice.get(url).json["songs"]] == [3, 2, 1]
    assert alice.delete(url + "/songs/2").status_code == 200
    assert alice.delete(url).status_code == 200


def test_queue_limits_and_saved_keys(room):
    owner = login(room, "Alice")
    url = create(owner)
    k = room.config["KARAOKE_INSTANCE"]
    for name in ["Blue", "C"]:
        owner.post(url + "/songs", json={"path": f"/music/{name}.mp4"})
    k.singer_manager.save_key("Alice", "/music/Blue.mp4", 2)
    k.queue_manager._preferences.get_or_default = {"limit_user_songs_by": 1}.get
    result = owner.post(url + "/queue", json={}).json
    assert result["added"] == result["skipped"] == 1
    assert k.queue_manager.queue[0]["semitones"] == 2


def test_personal_video_download(room):
    owner = login(room, "Alice")
    other = login(room, "Bob")
    url = create(owner)
    k = room.config["KARAOKE_INSTANCE"]
    video = {"title": "Test", "video_id": "abcdefghijk"}
    assert other.get(url).status_code == 404
    assert other.post(url + "/videos", json=video).status_code >= 400
    assert owner.post(url + "/videos", json=dict(video, video_id="bad")).status_code >= 400
    assert owner.post(url + "/videos", json=video).json["status"] == "pending"
    assert owner.post(url + "/videos", json=video).status_code == 409

    def song():
        return owner.get(url).json["songs"][0]

    assert song()["status"] == "pending"
    retry = url + "/songs/1/download"
    assert other.post(retry).status_code >= 400
    assert owner.post(retry).json["status"] == "pending"
    assert [r["enqueue"] for r in k.download_manager.pending_downloads] == [False]
    assert not k.queue_manager.queue
    k.download_manager.pending_downloads.clear()
    path = "/music/Test---abcdefghijk.mp4"
    k.db.execute(
        "INSERT INTO songs(file_path,format,youtube_id) VALUES (?, 'mp4', ?)",
        (path, video["video_id"]),
    )
    k.song_manager.songs.add(path)
    assert song()["status"] == "ready"
    assert owner.post(retry).json["status"] == "ready"
    k.db.delete_by_path(path)
    assert song()["status"] == "offline"
    assert owner.post(retry).json["status"] == "pending"
