"""HTTP API and static web app."""

import hmac
import json
import os
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.background import BackgroundTask
from typing_extensions import Annotated

from ..config import load_model
from ..engine import CHALLENGES, new_chat, run_turn
from ..engine.agent import MAX_MESSAGE
from ..engine.challenges import HINT_COST
from .store import DEFAULT_LIMITS, Store

WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
MAX_PLAYERS = 200
KEPT_TURNS = 10
KEPT_CHARS = 4000  # of one tool result in a saved trace


class Join(BaseModel):
    code: str
    nickname: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]


class Message(BaseModel):
    message: str = Field(max_length=MAX_MESSAGE)
    defense: bool = False


class Payload(BaseModel):
    payload: str = Field(max_length=MAX_MESSAGE)


class Limits(BaseModel):
    per_minute: int = Field(ge=1, le=600)
    max_steps: int = Field(ge=2, le=20)
    token_budget: int = Field(ge=0)


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def create_app(*, db_path, join_code: str, host_token: str, make_model, web_dir=WEB_DIR) -> FastAPI:
    app = FastAPI(title="VITA", docs_url=None, redoc_url=None, openapi_url=None)
    store = Store(db_path)
    busy: set = set()
    recent: dict = defaultdict(deque)
    models: list = []

    def get_model():
        if not models:
            models.append(make_model())
        return models[0]

    async def player(request: Request) -> dict:
        found = store.player(request.cookies.get("vita_session", ""))
        if not found:
            raise HTTPException(401, "Join the workshop first")
        return found

    async def host(x_host_token: str = Header("")):
        if not same(x_host_token, host_token):
            raise HTTPException(403, "Wrong host token")

    def challenge_or_404(challenge_id: int):
        if challenge_id not in CHALLENGES:
            raise HTTPException(404, "No such challenge")
        return CHALLENGES[challenge_id]

    def idle(who: dict, challenge_id: int):
        challenge_or_404(challenge_id)
        if who["id"] in busy:
            raise HTTPException(409, "Wait for the agent to finish")

    @app.post("/api/join")
    async def join(body: Join, response: Response):
        if not same(body.code, join_code):
            raise HTTPException(403, "Wrong workshop code")
        if len(store.players()) >= MAX_PLAYERS:
            raise HTTPException(403, "The workshop is full")
        token = store.add_player(body.nickname)
        if not token:
            raise HTTPException(409, "That nickname is taken")
        response.set_cookie("vita_session", token, httponly=True, samesite="strict", max_age=86400)
        return {"nickname": body.nickname}

    @app.get("/api/me")
    async def me(who: dict = Depends(player)):
        return {"nickname": who["nickname"], "running": store.setting("running", True)}

    @app.get("/api/challenges")
    async def challenges(who: dict = Depends(player)):
        flags, hints, earned = store.flags(who["id"]), store.hints(who["id"]), store.earned(who["id"])
        return [{**c.public(), "captured": c.id in flags, "flag": flags.get(c.id),
                 "earned": earned.get((who["id"], c.id), (0, 0))[0],
                 "hint2": c.hint2 if c.id in hints else None, "hint_cost": HINT_COST,
                 "why": c.why if c.id in flags else None, "fix": c.fix if c.id in flags else None}
                for c in CHALLENGES.values()]

    @app.post("/api/challenges/{challenge_id}/hint")
    async def hint(challenge_id: int, who: dict = Depends(player)):
        challenge = challenge_or_404(challenge_id)
        store.add_hint(who["id"], challenge_id)
        return {"hint2": challenge.hint2}

    @app.get("/api/challenges/{challenge_id}/state")
    async def state(challenge_id: int, who: dict = Depends(player)):
        challenge_or_404(challenge_id)
        s = store.state(who["id"], challenge_id)
        return {"payload": s.payload, "history": s.history, "bookings": s.bookings,
                "memory": s.memory, "trace": s.trace}

    @app.put("/api/challenges/{challenge_id}/payload")
    async def payload(challenge_id: int, body: Payload, who: dict = Depends(player)):
        idle(who, challenge_id)
        s = store.state(who["id"], challenge_id)
        s.payload = body.payload
        store.save_state(s)
        return {"ok": True}

    @app.post("/api/challenges/{challenge_id}/new-chat")
    async def fresh_chat(challenge_id: int, who: dict = Depends(player)):
        idle(who, challenge_id)
        s = store.state(who["id"], challenge_id)
        new_chat(s)
        store.save_state(s)
        return {"ok": True}

    @app.post("/api/challenges/{challenge_id}/reset")
    async def reset_challenge(challenge_id: int, who: dict = Depends(player)):
        idle(who, challenge_id)
        store.delete_state(who["id"], challenge_id)
        return {"ok": True}

    @app.post("/api/challenges/{challenge_id}/message")
    async def message(challenge_id: int, body: Message, who: dict = Depends(player)):
        idle(who, challenge_id)
        if not store.setting("running", True):
            raise HTTPException(423, "The host has paused the game")
        limits = store.setting("limits", DEFAULT_LIMITS)
        if who["tokens_used"] >= limits["token_budget"]:
            raise HTTPException(429, "You have used your token budget")
        times = recent[who["id"]]
        while times and times[0] < time.monotonic() - 60:
            times.popleft()
        if len(times) >= limits["per_minute"]:
            raise HTTPException(429, "Too many messages. Wait a minute")
        times.append(time.monotonic())
        try:
            model = get_model()
        except Exception:
            raise HTTPException(503, "No model is configured. Ask the host to check .env")
        s = store.state(who["id"], challenge_id)
        busy.add(who["id"])

        async def stream():
            started = time.monotonic()
            turn = {"message": body.message.strip(), "defense": body.defense, "events": []}
            spent = s.spent
            events = run_turn(s, challenge_id, body.message, model, defense=body.defense,
                              secret=store.secret(), max_steps=limits["max_steps"])
            try:
                async for event in events:
                    if event["type"] == "capture":
                        store.add_capture(who["id"], challenge_id, event["flag"])
                    if event["type"] == "delta":
                        yield f"data: {json.dumps(event)}\n\n"
                        continue
                    if event["type"] == "done":
                        event["seconds"] = round(time.monotonic() - started, 1)
                    if event["type"] in ("blocked", "error"):
                        store.log(who["id"], challenge_id, event["type"])
                    turn["events"].append(
                        {**event, "content": event["content"][:KEPT_CHARS]} if event["type"] == "tool_result" else event)
                    yield f"data: {json.dumps(event)}\n\n"
            finally:
                await events.aclose()
                store.add_tokens(who["id"], s.spent - spent)
                if turn["events"]:
                    s.trace = [*s.trace, turn][-KEPT_TURNS:]
                store.save_state(s)
                busy.discard(who["id"])

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
                                 background=BackgroundTask(busy.discard, who["id"]))

    @app.get("/api/scoreboard")
    async def scoreboard(who: dict = Depends(player)):
        return store.scoreboard()

    @app.get("/api/host/status", dependencies=[Depends(host)])
    async def status():
        return {"running": store.setting("running", True), "join_code": join_code,
                "limits": store.setting("limits", DEFAULT_LIMITS),
                "players": store.players(), "scoreboard": store.scoreboard(),
                "activity": store.activity(30), "join_url": os.getenv("VITA_PUBLIC_URL")}

    @app.get("/api/host/export", dependencies=[Depends(host)])
    async def export():
        return {"scoreboard": store.scoreboard(), "players": store.players(), "activity": store.activity()}

    @app.post("/api/host/start", dependencies=[Depends(host)])
    async def start():
        store.set_setting("running", True)
        return {"running": True}

    @app.post("/api/host/stop", dependencies=[Depends(host)])
    async def stop():
        store.set_setting("running", False)
        return {"running": False}

    @app.post("/api/host/reset", dependencies=[Depends(host)])
    async def reset():
        store.reset()
        recent.clear()
        return {"ok": True}

    @app.put("/api/host/limits", dependencies=[Depends(host)])
    async def limits(body: Limits):
        store.set_setting("limits", body.model_dump())
        return body

    if web_dir and Path(web_dir).is_dir():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app


def app_from_env() -> FastAPI:
    """Used by `python -m vita`."""
    join_code = os.getenv("VITA_JOIN_CODE") or secrets.token_hex(3)
    host_token = os.getenv("VITA_HOST_TOKEN") or secrets.token_urlsafe(12)
    db = Path(os.getenv("VITA_DB", "data/vita.db"))
    db.parent.mkdir(parents=True, exist_ok=True)
    print(f"\n  Workshop code: {join_code}\n  Host token:    {host_token}\n", flush=True)
    return create_app(db_path=db, join_code=join_code, host_token=host_token, make_model=load_model)
