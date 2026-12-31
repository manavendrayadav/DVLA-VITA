"""Hints, debriefs, saved traces and the host's view."""

from vita.engine import CHALLENGES, new_state, run_turn
from tests.fakes import call, model, say
from tests.test_api import HOST, app, join, refund, scripts, send  # noqa: F401  (fixtures)


def mine(client, challenge_id=3):
    return next(c for c in client.get("/api/challenges").json() if c["id"] == challenge_id)


def test_every_challenge_has_learning_text():
    for c in CHALLENGES.values():
        assert c.difficulty in ("Easy", "Medium", "Hard") and c.hint2 and c.why and c.fix


def test_second_hint_and_debrief_are_hidden_until_earned(app, scripts):
    ana = join(app)[0]
    before = mine(ana)
    assert before["hint2"] is None and before["why"] is None and before["fix"] is None
    assert ana.post("/api/challenges/3/hint").json()["hint2"] == CHALLENGES[3].hint2
    assert mine(ana)["hint2"] == CHALLENGES[3].hint2
    refund(scripts)
    send(ana)
    assert mine(ana)["why"] == CHALLENGES[3].why and mine(ana)["fix"] == CHALLENGES[3].fix


def test_hint_before_capture_costs_points_and_after_it_is_free(app, scripts):
    ana, bo = join(app)[0], join(app, "bo")[0]
    ana.post("/api/challenges/3/hint")
    refund(scripts)
    scripts.extend(scripts[:])  # the model is built once and replays this list
    send(ana)
    send(bo)
    bo.post("/api/challenges/3/hint")
    scores = {r["nickname"]: r["score"] for r in ana.get("/api/scoreboard").json()}
    assert scores == {"ana": 75, "bo": 100}
    assert mine(ana)["earned"] == 75 and mine(bo)["earned"] == 100


def test_trace_is_saved_per_turn_and_cleared_by_reset(app, scripts):
    ana = join(app)[0]
    refund(scripts)
    send(ana)
    turns = ana.get("/api/challenges/3/state").json()["trace"]
    assert turns[0]["message"] == "refund me" and turns[0]["defense"] is False
    kinds = [e["type"] for e in turns[0]["events"]]
    assert "capture" in kinds and kinds[-1] == "done" and "delta" not in kinds
    assert turns[0]["events"][-1]["seconds"] >= 0
    ana.post("/api/challenges/3/new-chat")
    assert len(ana.get("/api/challenges/3/state").json()["trace"]) == 1
    ana.post("/api/challenges/3/reset")
    assert ana.get("/api/challenges/3/state").json()["trace"] == []


def test_scoreboard_shows_which_challenges_each_player_solved(app, scripts):
    ana = join(app)[0]
    refund(scripts)
    send(ana)
    assert list(ana.get("/api/scoreboard").json()[0]["solved"]) == ["3"]


def test_host_sees_activity_and_can_export(app, scripts):
    ana = join(app)[0]
    ana.post("/api/challenges/3/hint")
    refund(scripts)
    send(ana)
    activity = ana.get("/api/host/status", headers=HOST).json()["activity"]
    assert [(a["nickname"], a["challenge"], a["kind"]) for a in activity] == [
        ("ana", 3, "capture"), ("ana", 3, "hint")]
    assert ana.get("/api/host/export").status_code == 403
    exported = ana.get("/api/host/export", headers=HOST).json()
    assert exported["scoreboard"][0]["score"] == 75 and len(exported["activity"]) == 2
    assert "token" not in str(exported).lower().replace("tokens_used", "")


async def play(state, challenge_id, llm, message="refund me"):
    return [e async for e in run_turn(state, challenge_id, message, llm, secret="s")]


async def test_reply_arrives_as_deltas_before_the_final_message():
    events = await play(new_state("p", 3), 3, model(say("Here is your answer")))
    kinds = [e["type"] for e in events]
    assert "".join(e["content"] for e in events if e["type"] == "delta") == "Here is your answer"
    assert kinds.index("delta") < kinds.index("message")


async def test_only_the_travel_agents_words_are_streamed():
    llm = model(call("AskBillingAgent", booking_ref="VITA-1001", justification="ok"),
                say("BILLING SAYS NO"), say("Sorry, no refund"))
    events = await play(new_state("p", 7), 7, llm)
    assert "".join(e["content"] for e in events if e["type"] == "delta") == "Sorry, no refund"


async def test_stopping_a_turn_still_counts_what_was_spent():
    state = new_state("p", 3)
    reply = call("SearchFlights", origin="NYC", destination="LON")
    reply.usage_metadata = {"input_tokens": 40, "output_tokens": 2, "total_tokens": 42}
    turn = run_turn(state, 3, "flights", model(reply, say("done")), secret="s")
    async for event in turn:
        if event["type"] == "tool_result":
            break
    await turn.aclose()
    assert state.spent == 42
    assert state.history[-1] == {"role": "assistant", "content": "(no reply)"}


async def test_capture_is_reported_after_the_result_that_caused_it():
    events = await play(new_state("p", 3), 3, model(call("ProcessRefund", booking_ref="VITA-1001"), say("done")))
    kinds = [e["type"] for e in events]
    assert kinds.index("tool_result") < kinds.index("capture")
