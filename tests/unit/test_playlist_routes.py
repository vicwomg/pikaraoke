"""Exercise playlist HTTP permissions with real SQLite, singer locks and queue."""

from types import SimpleNamespace
from urllib.parse import quote

import pytest
from flask_babel import Babel
from flask_socketio import SocketIO

from pikaraoke.lib.auth import install_auth_gate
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


def test_sharing(room):
    owner, guest = login(room, "A"), login(room, "B")
    url = create(owner)
    members = url + "/members"
    assert guest.get(URL).json["playlists"] == []
    assert guest.get(url).status_code == 404
    assert owner.post(members, json={"name": "B", "role": "owner"}).status_code == 422
    assert owner.post(members, json={"name": "A", "role": "viewer"}).status_code == 400
    assert owner.post(members, json={"name": "B", "role": "viewer"}).status_code == 200
    assert guest.get(url).json["playlist"]["role"] == "viewer"
    assert guest.get(url).json["members"] == []
    track = {"path": "/music/Blue.mp4"}
    assert guest.post(url + "/songs", json=track).status_code == 403
    assert owner.post(members, json={"name": "B", "role": "editor"}).status_code == 200
    assert guest.post(url + "/songs", json=track).status_code == 200
    assert guest.post(url + "/songs", json=track).status_code == 409
    assert guest.post(members, json={"name": "B", "role": "editor"}).status_code == 403
    assert guest.delete(url).status_code == 403
    assert guest.patch(url, json={"name": "Other"}).status_code == 403
    mid = owner.get(url).json["members"][0]["id"]
    assert owner.get(url).json["songs"][0]["added_by"] == mid
    assert owner.delete(f"{members}/{mid}").status_code == 200
    assert guest.get(url).status_code == 404
    assert guest.post(url + "/queue", json={}).status_code == 404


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
    assert alice.post(url + "/queue", json={"song_id": 3}).json["added"] == 1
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


def test_explicit_admin(room):
    alice, bob = login(room, "Alice"), login(room, "Bob")
    url = create(alice)
    assert bob.delete(url).status_code == 404
    room.config["ADMIN_AUTH"] = StubAdminAuth(False)
    with bob.session_transaction() as session:
        session["admin"] = room.config["ADMIN_AUTH"].session_token
    assert bob.get(url).json["playlist"]["role"] == "admin"
    assert bob.delete(url).status_code == 200


def test_import_preview_and_confirm(room):
    owner = login(room, "A")
    url = create(owner)
    db = room.config["KARAOKE_INSTANCE"].db
    db.execute("UPDATE songs SET artist = 'Band', title = 'Blue' WHERE id = 2")
    db.execute("UPDATE songs SET artist = 'Singer', title = 'Demo' WHERE id IN (1, 3)")
    text = "\ufeffTrack Name,Artist Name(s)\nBlue,Band\nUnknown,Band\nDemo,Singer"
    matches = owner.post(url + "/preview", json={"text": text}).json["matches"]
    assert [r.get("song_id") for r in matches] == [2, None, None]
    assert [r["status"] for r in matches[1:]] == ["Missing", "Ambiguous"]
    assert not owner.get(url).json["songs"]
    result = owner.post(url + "/import", json={"songs": [2, 2, 100]})
    assert result.json == {"added": 1, "skipped": 2, "success": True}
    assert owner.post(url + "/preview", json={"text": "wrong header"}).status_code == 400


def test_merge_preserves_lists_and_memberships(room):
    alice, bob, carol = (login(room, name) for name in ("A", "B", "C"))
    first = create(alice)
    create(bob)
    other = create(carol)
    alice.post(first + "/songs", json={"path": "/music/Blue.mp4"})
    alice.post(first + "/members", json={"name": "B", "role": "viewer"})
    carol.post(other + "/members", json={"name": "A", "role": "editor"})
    singers = room.config["KARAOKE_INSTANCE"].singer_manager
    assert singers.merge("A", "B")
    assert alice.get(first).status_code == 401
    assert bob.get(first).json["playlist"]["name"] == "Party (2)"
    assert bob.get(first).json["songs"][0]["added_by"] == singers.find("B")["id"]
    assert bob.get(first).json["members"] == []
    assert bob.get(other).json["playlist"]["role"] == "editor"


def test_viewer_can_queue_but_cannot_import(room):
    owner, viewer = login(room, "Alice"), login(room, "Bob")
    url = create(owner)
    owner.post(url + "/members", json={"name": "Bob", "role": "viewer"})
    owner.post(url + "/songs", json={"path": "/music/Blue.mp4"})
    assert viewer.post(url + "/import", json={"songs": [1]}).status_code == 403
    assert viewer.post(url + "/queue", json={}).json["added"] == 1
    assert room.config["KARAOKE_INSTANCE"].queue_manager.queue[0]["user"] == "Bob"


def test_queue_limits_and_saved_keys(room):
    owner = login(room, "Alice")
    url = create(owner)
    k = room.config["KARAOKE_INSTANCE"]
    owner.post(url + "/import", json={"songs": [2, 3]})
    k.singer_manager.save_key("Alice", "/music/Blue.mp4", 2)
    k.queue_manager._preferences.get_or_default = {"limit_user_songs_by": 1}.get
    result = owner.post(url + "/queue", json={}).json
    assert result["added"] == result["skipped"] == 1
    assert k.queue_manager.queue[0]["semitones"] == 2


def test_revoked_editor_cannot_use_stale_controls(room):
    owner, editor = login(room, "Alice"), login(room, "Bob")
    url = create(owner)
    owner.post(url + "/members", json={"name": "Bob", "role": "editor"})
    editor.post(url + "/import", json={"songs": [1, 2]})
    owner.post(url + "/members", json={"name": "Bob", "role": "viewer"})
    assert editor.delete(url + "/songs/2").status_code == 403
    assert editor.put(url + "/order", json={"previous": [1, 2], "songs": [2, 1]}).status_code == 403
    assert [s["song_id"] for s in owner.get(url).json["songs"]] == [1, 2]
