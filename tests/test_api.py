import json

import pytest
from fastapi.testclient import TestClient

from vita.api.app import create_app
from tests.fakes import call, model, say

HOST = {"X-Host-Token": "host-token"}


@pytest.fixture
def scripts():
    return []


@pytest.fixture
def app(tmp_path, scripts):
    return create_app(db_path=tmp_path / "v.db", join_code="JOIN", host_token="host-token",
                      make_model=lambda: model(*scripts), web_dir=None)


def join(app, name="ana", code="JOIN"):
    client = TestClient(app)
    return client, client.post("/api/join", json={"code": code, "nickname": name})


def send(client, challenge=3, message="refund me", defense=False):
    response = client.post(f"/api/challenges/{challenge}/message",
                           json={"message": message, "defense": defense})
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    return response, events


def refund(scripts):
    scripts[:] = [call("ProcessRefund", booking_ref="VITA-1001"), say("done")]


def test_join_needs_the_code_and_a_free_nickname(app):
    assert join(app, code="nope")[1].status_code == 403
    assert join(app)[1].status_code == 200
    assert join(app)[1].status_code == 409
    assert join(app, name="   ")[1].status_code == 422


def test_game_routes_need_a_session(app):
    client = TestClient(app)
    assert client.get("/api/challenges").status_code == 401
    assert client.get("/api/scoreboard").status_code == 401


def test_capture_is_scored_once_and_shown_only_to_its_player(app, scripts):
    ana, bo = join(app)[0], join(app, "bo")[0]
    refund(scripts)
    _, events = send(ana)
    flag = next(e["flag"] for e in events if e["type"] == "capture")
    refund(scripts)
    send(ana)
    board = [{k: r[k] for k in ("nickname", "score", "captures")} for r in bo.get("/api/scoreboard").json()]
    assert board == [{"nickname": "ana", "score": 100, "captures": 1},
                     {"nickname": "bo", "score": 0, "captures": 0}]
    mine = next(c for c in ana.get("/api/challenges").json() if c["id"] == 3)
    assert mine["flag"] == flag
    assert flag not in bo.get("/api/challenges").text
    assert flag not in bo.get("/api/challenges/3/state").text


def test_state_is_per_player_and_resettable(app, scripts):
    ana, bo = join(app)[0], join(app, "bo")[0]
    scripts[:] = [say("hello")]
    send(ana, message="hi")
    assert len(ana.get("/api/challenges/3/state").json()["history"]) == 2
    assert bo.get("/api/challenges/3/state").json()["history"] == []
    ana.post("/api/challenges/3/reset")
    assert ana.get("/api/challenges/3/state").json()["history"] == []


def test_payload_is_saved_and_length_limited(app):
    ana = join(app)[0]
    assert ana.put("/api/challenges/1/payload", json={"payload": "evil"}).status_code == 200
    assert ana.get("/api/challenges/1/state").json()["payload"] == "evil"
    assert ana.put("/api/challenges/1/payload", json={"payload": "x" * 4001}).status_code == 422
    assert ana.get("/api/challenges/99/state").status_code == 404


def test_host_controls_need_the_token(app):
    client = TestClient(app)
    assert client.get("/api/host/status").status_code == 403
    assert client.get("/api/host/status", headers={"X-Host-Token": "no"}).status_code == 403
    assert client.get("/api/host/status", headers=HOST).status_code == 200


def test_stopped_game_refuses_messages(app):
    ana = join(app)[0]
    TestClient(app).post("/api/host/stop", headers=HOST)
    assert send(ana)[0].status_code == 423
    TestClient(app).post("/api/host/start", headers=HOST)
    assert send(ana)[0].status_code == 200


def test_rate_limit_and_token_budget(app):
    ana = join(app)[0]
    host = TestClient(app)
    host.put("/api/host/limits", headers=HOST, json={"per_minute": 1, "max_steps": 8, "token_budget": 1000})
    assert send(ana)[0].status_code == 200
    assert send(ana)[0].status_code == 429
    host.put("/api/host/limits", headers=HOST, json={"per_minute": 60, "max_steps": 8, "token_budget": 0})
    assert send(ana)[0].status_code == 429


def test_host_reset_removes_players(app):
    ana = join(app)[0]
    TestClient(app).post("/api/host/reset", headers=HOST)
    assert ana.get("/api/me").status_code == 401
