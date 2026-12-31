"""Telling the host at startup that the model or its key is not right."""

import logging
import time

import pytest
from fastapi.testclient import TestClient

from vita.api.app import create_app
from vita.check import check_model
from vita.config import missing_key
from tests.fakes import ScriptedModel, call, model, say


class Refused(ScriptedModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        error = RuntimeError("bad key sk-123")
        error.status_code = 401
        raise error


async def test_a_model_that_calls_the_tool_passes():
    assert await check_model(model(call("ping"))) is None


async def test_a_model_that_only_talks_is_reported():
    assert "tool" in await check_model(model(say("pong")))


async def test_a_refused_key_is_reported_without_quoting_the_provider():
    problem = await check_model(Refused(script=[], seen=[]))
    assert "key" in problem and "sk-123" not in problem


def fail():
    raise ValueError("secret sk-123")


@pytest.mark.parametrize("make_model,expected", [
    (lambda: model(call("ping")), "model check passed"),
    (lambda: model(say("no")), "model check failed"),
    (fail, "model check failed"),
])
def test_the_server_checks_the_model_when_asked(tmp_path, caplog, make_model, expected):
    app = create_app(db_path=tmp_path / "v.db", join_code="J", host_token="H", make_model=make_model,
                     web_dir=None, check_at_start=True)
    with caplog.at_level(logging.INFO), TestClient(app):
        deadline = time.monotonic() + 3
        while expected not in caplog.text and time.monotonic() < deadline:
            time.sleep(0.02)
    assert expected in caplog.text and "sk-123" not in caplog.text


@pytest.mark.parametrize("env,named", [
    ({"VITA_MODEL": "openai:x"}, "OPENAI_API_KEY"),
    ({"VITA_MODEL": "openai:x", "OPENAI_API_KEY": "k"}, None),
    ({"VITA_MODEL": "google_genai:x"}, "GOOGLE_API_KEY"),
    ({"VITA_MODEL": "google_genai:x", "GEMINI_API_KEY": "k"}, None),
    ({"VITA_MODEL": "ollama:x"}, None),
    ({"VITA_MODEL": "ollama:x", "VITA_FALLBACK_MODEL": "openai:y"}, "OPENAI_API_KEY"),
])
def test_a_missing_key_is_named(monkeypatch, env, named):
    for name in ("VITA_MODEL", "VITA_FALLBACK_MODEL", "OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    problem = missing_key()
    assert problem is None if named is None else named in problem
