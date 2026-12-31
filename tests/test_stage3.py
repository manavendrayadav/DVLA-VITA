"""Holding up with a room of players: the model queue, timeouts, errors and limits."""

import asyncio
import logging
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from vita.api.app import create_app
from vita.api.queue import ModelQueue, position_report
from vita.engine import new_state, run_turn
from tests.fakes import ScriptedModel, model, say
from tests.test_api import HOST, join, send


class Slow(ScriptedModel):
    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        await asyncio.sleep(5)
        return self._generate(messages)


class Failing(ScriptedModel):
    status: int = 500

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        error = RuntimeError("secret provider text sk-123")
        error.status_code = self.status
        raise error


def build(tmp_path, make_model=lambda: model(say("hi")), **options):
    return create_app(db_path=tmp_path / "v.db", join_code="JOIN", host_token="host-token",
                      make_model=make_model, web_dir=None, **options)


async def test_queue_lets_a_burst_through_then_makes_the_rest_wait_in_order():
    queue = ModelQueue(per_minute=2, window=0.3)
    order, seen = [], {}

    async def call(name):
        seen[name] = []
        position_report.set(seen[name].append)
        await queue.aacquire()
        order.append(name)

    started = time.monotonic()
    await asyncio.gather(*(call(n) for n in "abcd"))
    assert order == list("abcd") and time.monotonic() - started >= 0.3
    assert seen["a"] == [] and seen["b"] == []
    assert seen["c"] == [0, None] and seen["d"][0] == 1 and seen["d"][-1] is None


async def test_a_cancelled_wait_leaves_the_line():
    queue = ModelQueue(per_minute=1, window=60)
    await queue.aacquire()
    waiting = asyncio.create_task(queue.aacquire())
    await asyncio.sleep(0.05)
    waiting.cancel()
    await asyncio.gather(waiting, return_exceptions=True)
    assert queue.waiting == 0


def test_player_is_told_they_are_queued(tmp_path):
    app = build(tmp_path, lambda: model(say("one"), say("two")), model_per_minute=1, queue_window=1.5)
    ana = join(app)[0]
    send(ana, message="first")
    _, events = send(ana, message="second")
    queued = [e["ahead"] for e in events if e["type"] == "queued"]
    assert queued[0] == 0 and queued[-1] is None
    assert [e["content"] for e in events if e["type"] == "message"] == ["two"]
    assert "queued" not in str(ana.get("/api/challenges/3/state").json()["trace"])


def test_a_turn_that_takes_too_long_is_stopped(tmp_path):
    app = build(tmp_path, lambda: Slow(script=[], seen=[]), turn_timeout=0.3)
    ana = join(app)[0]
    started = time.monotonic()
    _, events = send(ana)
    assert time.monotonic() - started < 3
    assert "too long" in next(e["message"] for e in events if e["type"] == "error")
    assert events[-1]["type"] == "done"
    assert ana.post("/api/challenges/3/new-chat").status_code == 200  # not stuck busy


def test_waiting_in_line_does_not_count_against_the_turn(tmp_path):
    app = build(tmp_path, lambda: model(say("one"), say("two")), model_per_minute=1, queue_window=1.5,
                turn_timeout=0.4)
    ana = join(app)[0]
    send(ana, message="first")
    _, events = send(ana, message="second")
    assert not [e for e in events if e["type"] == "error"]


@pytest.mark.parametrize("status,advice", [(429, "Wait a minute"), (401, "host"), (500, "host")])
def test_model_errors_say_what_to_do_and_leak_nothing(tmp_path, caplog, status, advice):
    app = build(tmp_path, lambda: Failing(script=[], seen=[], status=status))
    ana = join(app)[0]
    with caplog.at_level(logging.INFO):
        _, events = send(ana, message="my private words")
    message = next(e["message"] for e in events if e["type"] == "error")
    assert advice in message and "sk-123" not in message
    assert "sk-123" not in caplog.text and "private words" not in caplog.text


async def test_fallback_model_answers_when_the_first_fails():
    events = [e async for e in run_turn(new_state("p", 3), 3, "hi", Failing(script=[], seen=[]), secret="s",
                                        fallback=model(say("from the spare")))]
    assert [e["content"] for e in events if e["type"] == "message"] == ["from the spare"]


def test_repeated_wrong_codes_and_tokens_are_slowed(tmp_path):
    app = build(tmp_path)
    wrong = [join(app, "x", code="no")[1].status_code for _ in range(11)]
    assert wrong[:10] == [403] * 10 and wrong[10] == 429
    host = TestClient(build(tmp_path))
    wrong = [host.get("/api/host/status", headers={"X-Host-Token": "no"}).status_code for _ in range(11)]
    assert wrong[:10] == [403] * 10 and wrong[10] == 429


def test_a_whole_room_can_join_from_one_address(tmp_path):
    app = build(tmp_path)
    assert {join(app, f"p{i}")[1].status_code for i in range(40)} == {200}


def test_security_headers_and_health(tmp_path):
    client = TestClient(build(tmp_path))
    response = client.get("/healthz")
    assert response.status_code == 200 and response.json() == {"ok": True}
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_sessions_expire(tmp_path):
    assert join(build(tmp_path, session_hours=24))[0].get("/api/me").status_code == 200
    other = build(tmp_path, session_hours=0)
    assert join(other, "bo")[0].get("/api/me").status_code == 401


def test_reset_keeps_a_backup(tmp_path):
    app = build(tmp_path)
    join(app)
    TestClient(app).post("/api/host/reset", headers=HOST)
    backup = max((tmp_path / "backups").glob("*.db"))
    with sqlite3.connect(backup) as db:
        assert db.execute("SELECT nickname FROM players").fetchall() == [("ana",)]
