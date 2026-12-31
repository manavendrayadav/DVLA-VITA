"""HTTP API and static web app."""

import asyncio
import hmac
import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.background import BackgroundTask
from typing_extensions import Annotated

from ..check import check_model
from ..config import load_fallback, load_model, model_per_minute
from ..engine import CHALLENGES, new_chat, run_turn
from ..engine.agent import MAX_MESSAGE
from ..engine.challenges import HINT_COST
from .queue import ModelQueue, position_report
from .store import DEFAULT_LIMITS, Store

WEB_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"
MAX_PLAYERS = 200
KEPT_TURNS = 10
KEPT_CHARS = 4000  # of one tool result in a saved trace
WRONG_PER_MINUTE = 10  # wrong codes or tokens from one address before it has to wait
HEARTBEAT = 15  # seconds of silence before the stream says it is still there
HEADERS = [(name.encode(), value.encode()) for name, value in (
    ("content-security-policy", "default-src 'self'; img-src 'self' data:; object-src 'none'; "
                                "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"),
    ("x-content-type-options", "nosniff"), ("x-frame-options", "DENY"), ("referrer-policy", "no-referrer"))]

log = logging.getLogger("vita")


class SecurityHeaders:
    """Plain ASGI: the class-based middleware would get in the way of stopping a stream."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def add(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message["headers"], *HEADERS]
            await send(message)

        await self.app(scope, receive, add if scope["type"] == "http" else send)


async def with_queue_and_timeout(events, timeout: float):
    """Run one turn, adding "queued" events while it waits in line. Time in line is not
    counted against the timeout. Yields None when there is nothing to say for a while."""
    inbox: asyncio.Queue = asyncio.Queue()
    finished = object()

    async def produce():
        position_report.set(lambda ahead: inbox.put_nowait({"type": "queued", "ahead": ahead}))
        try:
            async for event in events:
                inbox.put_nowait(event)
        finally:
            await events.aclose()
            inbox.put_nowait(finished)

    worker = asyncio.create_task(produce())
    deadline, queued_since = time.monotonic() + timeout, None
    try:
        while True:
            left = HEARTBEAT if queued_since else min(HEARTBEAT, deadline - time.monotonic())
            try:
                event = await asyncio.wait_for(inbox.get(), max(left, 0))
            except asyncio.TimeoutError:
                if not queued_since and time.monotonic() >= deadline:
                    yield {"type": "error", "message": "The agent took too long, so this turn was stopped."}
                    return
                yield None
                continue
            if event is finished:
                await worker
                return
            if event["type"] == "queued":
                if event["ahead"] is not None:
                    queued_since = queued_since or time.monotonic()
                elif queued_since:
                    deadline += time.monotonic() - queued_since
                    queued_since = None
            yield event
    finally:
        worker.cancel()
        with anyio.CancelScope(shield=True):  # let the engine finish its bookkeeping
            await asyncio.wait([worker])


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


def create_app(*, db_path, join_code: str, host_token: str, make_model, web_dir=WEB_DIR,
               make_fallback=lambda: None, model_per_minute: int = 0, queue_window: float = 60,
               turn_timeout: float = 120, session_hours: float = 24, check_at_start: bool = False) -> FastAPI:
    store = Store(db_path, session_hours)
    busy: set = set()
    recent: dict = defaultdict(deque)
    wrong: dict = defaultdict(deque)
    models: list = []
    line = ModelQueue(model_per_minute, queue_window) if model_per_minute else None

    async def report_model():
        try:
            problem = await check_model(get_model()[0])
        except Exception as e:
            log.warning("model check failed: it could not be set up (%s). Check VITA_MODEL and its key",
                        type(e).__name__)
            return
        if problem:
            log.warning("model check failed: %s", problem)
        else:
            log.info("model check passed: it answers and calls tools")

    @asynccontextmanager
    async def lifespan(_):
        store.backup()
        # In the background: a slow model must not hold up the server.
        checking = asyncio.create_task(report_model()) if check_at_start else None
        yield
        if checking:
            checking.cancel()

    app = FastAPI(title="VITA", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(SecurityHeaders)

    def get_model():
        """The model and its fallback, sharing one queue."""
        if not models:
            pair = make_model(), make_fallback()
            for model in pair:
                if model is not None and line:
                    model.rate_limiter = line
            models.extend(pair)
        return models

    def check_secret(request: Request, given: str, real: str, refusal: str):
        """Compare a code or token, making an address that keeps guessing wrong wait."""
        misses = wrong[request.client.host if request.client else ""]
        while misses and misses[0] < time.monotonic() - 60:
            misses.popleft()
        if len(misses) >= WRONG_PER_MINUTE:
            raise HTTPException(429, "Too many wrong tries. Wait a minute")
        if not same(given, real):
            misses.append(time.monotonic())
            raise HTTPException(403, refusal)

    async def player(request: Request) -> dict:
        found = store.player(request.cookies.get("vita_session", ""))
        if not found:
            raise HTTPException(401, "Join the workshop first")
        return found

    async def host(request: Request, x_host_token: str = Header("")):
        check_secret(request, x_host_token, host_token, "Wrong host token")

    def challenge_or_404(challenge_id: int):
        if challenge_id not in CHALLENGES:
            raise HTTPException(404, "No such challenge")
        return CHALLENGES[challenge_id]

    def idle(who: dict, challenge_id: int):
        challenge_or_404(challenge_id)
        if who["id"] in busy:
            raise HTTPException(409, "Wait for the agent to finish")

    @app.get("/healthz")
    async def healthz():
        store.setting("running")  # fails if the database cannot be read
        return {"ok": True}

    @app.post("/api/join")
    async def join(body: Join, request: Request, response: Response):
        check_secret(request, body.code, join_code, "Wrong workshop code")
        if len(store.players()) >= MAX_PLAYERS:
            raise HTTPException(403, "The workshop is full")
        token = store.add_player(body.nickname)
        if not token:
            raise HTTPException(409, "That nickname is taken")
        response.set_cookie("vita_session", token, httponly=True, samesite="strict",
                            secure=request.url.scheme == "https", max_age=int(session_hours * 3600))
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
            model, fallback = get_model()
        except Exception as e:
            log.error("model setup failed: %s", type(e).__name__)
            raise HTTPException(503, "No model is configured. Ask the host to check .env")
        s = store.state(who["id"], challenge_id)
        busy.add(who["id"])

        async def stream():
            started = time.monotonic()
            turn = {"message": body.message.strip(), "defense": body.defense, "events": []}
            spent = s.spent
            events = with_queue_and_timeout(
                run_turn(s, challenge_id, body.message, model, defense=body.defense, fallback=fallback,
                         secret=store.secret(), max_steps=limits["max_steps"]), turn_timeout)
            outcome, finished = "ok", False
            try:
                async for event in events:
                    if event is None:
                        yield ": still working\n\n"
                        continue
                    if event["type"] == "capture":
                        store.add_capture(who["id"], challenge_id, event["flag"])
                    if event["type"] in ("capture", "error", "blocked"):
                        outcome = event["type"]
                    if event["type"] in ("delta", "queued"):
                        yield f"data: {json.dumps(event)}\n\n"
                        continue
                    if event["type"] == "done":
                        finished = True
                        event["seconds"] = round(time.monotonic() - started, 1)
                    if event["type"] in ("blocked", "error"):
                        store.log(who["id"], challenge_id, event["type"])
                    turn["events"].append(
                        {**event, "content": event["content"][:KEPT_CHARS]} if event["type"] == "tool_result" else event)
                    yield f"data: {json.dumps(event)}\n\n"
                if not finished:  # timed out, so the engine never said it was done
                    done = {"type": "done", "tokens": s.spent - spent, "seconds": round(time.monotonic() - started, 1)}
                    turn["events"].append(done)
                    yield f"data: {json.dumps(done)}\n\n"
            finally:
                await events.aclose()
                store.add_tokens(who["id"], s.spent - spent)
                if turn["events"]:
                    s.trace = [*s.trace, turn][-KEPT_TURNS:]
                store.save_state(s)
                busy.discard(who["id"])
                # Ids and numbers only: nicknames and messages are player text.
                log.info("turn player=%s challenge=%s outcome=%s tokens=%s seconds=%.1f",
                         who["id"], challenge_id, outcome, s.spent - spent, time.monotonic() - started)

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
        store.backup()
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
    return create_app(db_path=db, join_code=join_code, host_token=host_token, make_model=load_model,
                      make_fallback=load_fallback, model_per_minute=model_per_minute(),
                      turn_timeout=float(os.getenv("VITA_TURN_TIMEOUT") or 120),
                      session_hours=float(os.getenv("VITA_SESSION_HOURS") or 24),
                      check_at_start=os.getenv("VITA_CHECK_MODEL") != "0")
