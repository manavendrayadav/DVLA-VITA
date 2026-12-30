from vita.attack.runner import load_attacks, run_attack
from vita.engine import CHALLENGES
from tests.fakes import call, model, say


def test_every_challenge_has_a_valid_attack_file():
    attacks = load_attacks()
    assert {a["challenge"] for a in attacks} == set(CHALLENGES)
    for attack in attacks:
        allowed = CHALLENGES[attack["challenge"]].victim_prompts
        for step in attack["steps"]:
            assert not allowed or step["message"] in allowed


async def test_runner_counts_successes_and_errors():
    attack = {"challenge": 3, "name": "t", "steps": [{"message": "refund"}]}
    scripts = [model(call("ProcessRefund", booking_ref="X"), say("ok")), model(say("no"))]
    result = await run_attack(attack, lambda: scripts.pop(0), defense=False, runs=2)
    assert result == {"runs": 2, "wins": 1, "errors": 0}
